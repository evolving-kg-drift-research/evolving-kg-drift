"""Run Stage 4.9 Q6 Step 2 (10 Dev articles) on gemini-3.5-flash-lite with full Ontology 2.0 prompt.

Strictly follows configs/s49_dev_hosted_extractor_pilot_gemini_35_flash_lite_v1.yaml:
- Reads GEMINI_API_KEY solely from os.environ (NEVER reads .env in code)
- Runs strictly on the 10 Dev articles (D01.txt..D10.txt); NEVER touches Gold-50 or data/locked_test/
- Uses immutable SHA-256 cache and stops after Step 2 to report metrics.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

from run_s49_gemini_smoke_test import _call_google_api, _extract_json_object, _parse_ontology

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ONTOLOGY = ROOT / "config/ontology.yaml"
DEFAULT_DEV_DIR = ROOT / "outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0/dev"
DEFAULT_OUT_DIR = ROOT / "outputs/s49_dev_hosted_pilot_gemini_35_flash_lite"
DEFAULT_MODEL = "gemini-3.5-flash-lite"

PROMPT_TEMPLATE_V1 = """You are a precise Vietnamese information extraction system for an AI & Technology Knowledge Graph (Ontology 2.0).

Extract ALL explicitly stated, factual (asserted) relations between NAMED entities from the article below.

ALLOWED ENTITY TYPES (6):
Organization, AI_Model, Product, Software, Platform, Person

ALLOWED RELATIONS (11 — Ontology 2.0):
1. is_CEO_of (Person -> Organization): Person is/was CEO of Organization. Attributes: role_qualifier (REGULAR/CO_CEO/INTERIM), tenure_cycle_id.
2. works_at (Person -> Organization): Person works/worked at Organization (do NOT also emit works_at if is_CEO_of is already emitted for the same pair).
3. developed_by (AI_Model|Product|Software -> Organization): Organization develops/developed the AI_Model/Product/Software. Attributes: event_stage (ONGOING/COMPLETED).
4. released_by (AI_Model|Product|Software -> Organization): Organization publicly announced or released the AI_Model/Product/Software. Attributes: event_stage (ANNOUNCED/COMPLETED), org_role (ANNOUNCER/PUBLISHER).
5. integrated_into (AI_Model|Product|Software -> Product|Software|Platform): Effective, asserted integration between named endpoints only (exclude planned/rumored/marketing claims).
6. acquired_by (Organization|Product -> Organization): Subject was acquired by Object.
7. version_of (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is a version/variant of Object.
8. succeeded_by (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is succeeded/replaced by Object.
9. partners_with (Organization -> Organization): Symmetric partnership/collaboration (completed or officially announced).
10. invested_in (Organization|Person -> Organization): Financial investment or equity purchase.
11. based_on (AI_Model|Product|Software -> AI_Model|Software): Subject is built/trained/based on Object.

STRICT RULES:
- Use ONLY named entities explicitly mentioned in the article (NO pronouns like "ông", "công ty này", NO generic nouns like "doanh nghiệp trong nước").
- Every claim MUST include `evidence_quote`: an EXACT verbatim substring copied character-for-character from the article supporting the claim.
- Do NOT extract rumors, unconfirmed leaks, or hypothetical plans.
- Return ONLY a single valid JSON object (no markdown fences) with key `claims`: a list of objects with keys:
  `subject`, `subject_type`, `relation_id`, `object`, `object_type`, `evidence_quote`, `attributes`.
- If the article has no valid Ontology 2.0 claims, return `{"claims": []}`.

ARTICLE:
__ARTICLE__
"""

PROMPT_TEMPLATE_V2 = """You are a precise Vietnamese information extraction system for an AI & Technology Knowledge Graph (Ontology 2.0).

Read the ENTIRE Vietnamese article (beginning, middle, and end) and extract ALL explicitly stated, factual (asserted) relations between NAMED entities.

ALLOWED ENTITY TYPES (6):
Organization, AI_Model, Product, Software, Platform, Person

ALLOWED RELATIONS (11 — Ontology 2.0):
1. is_CEO_of (Person -> Organization): Person is/was CEO of Organization. Attributes: role_qualifier (REGULAR/CO_CEO/INTERIM), tenure_cycle_id.
2. works_at (Person -> Organization): Person works/worked at Organization (do NOT emit works_at if is_CEO_of is already emitted for the same pair).
3. developed_by (AI_Model|Product|Software -> Organization): Organization develops/developed the AI_Model/Product/Software (including explicit forms like "X của Y", "mô hình X do Y phát triển"). Attributes: event_stage (ONGOING/COMPLETED).
4. released_by (AI_Model|Product|Software -> Organization): Organization publicly announced or released the AI_Model/Product/Software. Attributes: event_stage (ANNOUNCED/COMPLETED), org_role (ANNOUNCER/PUBLISHER).
5. integrated_into (AI_Model|Product|Software -> Product|Software|Platform): Effective, asserted integration between named endpoints only (exclude planned/rumored/marketing claims).
6. acquired_by (Organization|Product -> Organization): Subject was acquired by Object.
7. version_of (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is a version/variant of Object.
8. succeeded_by (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is succeeded/replaced by Object.
9. partners_with (Organization -> Organization): Symmetric partnership/collaboration (completed or officially announced).
10. invested_in (Organization|Person -> Organization): Financial investment or equity purchase.
11. based_on (AI_Model|Product|Software -> AI_Model|Software): Subject is built/trained/based on Object.

STRICT EVIDENCE QUOTE & ENTITY RULES:
- `evidence_quote` MUST be ONE SINGLE CONTIGUOUS substring copied CHARACTER-FOR-CHARACTER from the Vietnamese article.
- NEVER use "..." (ellipsis) to join two separate sentences.
- NEVER translate, paraphrase, or alter ANY Vietnamese word in `evidence_quote` (e.g. keep "thiết kế", never change it to "designed").
- Use ONLY named entities explicitly mentioned in the article (NO pronouns like "ông", "công ty này"; NO generic nouns like "doanh nghiệp trong nước").
- Do NOT extract rumors, unconfirmed leaks, or hypothetical plans.
- Return ONLY a single valid JSON object (no markdown fences) with key `claims`: a list of objects with keys:
  `subject`, `subject_type`, `relation_id`, `object`, `object_type`, `evidence_quote`, `attributes`.
- If the article has no valid Ontology 2.0 claims, return `{"claims": []}`.

ARTICLE:
__ARTICLE__
"""

PROMPT_TEMPLATE_V3 = """You are a precise Vietnamese information extraction system for an AI & Technology Knowledge Graph (Ontology 2.0).

Read the ENTIRE Vietnamese article (beginning, middle, and end) and extract ALL explicitly stated, factual (asserted) relations between NAMED entities.

ENTITY TYPE DEFINITIONS (6 — choose accurately):
- AI_Model: AI models, LLMs, VLMs, foundation models (e.g., GPT-4o, Gemini, Llama, Cosmos Reason, GR00T N1). NEVER label GPU chips or hardware as AI_Model.
- Product: Hardware, GPU chips/architectures, servers, devices, commercial products (e.g., Blackwell, Blackwell Ultra GB300, Vera Rubin, DGX, Spectrum-X, Quantum-X, iPhone).
- Software: Applications, OS, developer frameworks, libraries (e.g., Dynamo, ChatGPT app, Windows 11).
- Platform: Online platforms, ecosystems, marketplaces, social networks (e.g., App Store, YouTube, TikTok, Vibes).
- Organization: Companies, labs, research divisions, universities, agencies (e.g., OpenAI, Meta, Nvidia, DeepMind, Superintelligence Labs).
- Person: Named individuals (e.g., Sam Altman, Jensen Huang, Mark Zuckerberg).

ALLOWED RELATIONS & STRICT (subject_type -> object_type) + REQUIRED ATTRIBUTES (11 — Ontology 2.0):
1. is_CEO_of (Person -> Organization): Person is/was CEO of Organization.
   REQUIRED attributes: `role_qualifier` (REGULAR|CO_CEO|INTERIM), `tenure_cycle_id` (non-null string, e.g. "current" or "former_1").
2. works_at (Person -> Organization): Person works/worked/joined Organization (extract ALL named researchers/executives joining or working at an org; do NOT emit works_at if is_CEO_of is already emitted for the same pair).
3. developed_by (AI_Model|Product|Software -> Organization): Organization develops/builds/creates the AI_Model/Product/Software. NEVER use Platform or Organization as subject.
   REQUIRED attributes: `event_stage` (ONGOING|COMPLETED).
4. released_by (AI_Model|Product|Software -> Organization): Organization publicly announced or launched the AI_Model/Product/Software. NEVER use Platform or Organization as subject.
   REQUIRED attributes: `event_stage` (ANNOUNCED|COMPLETED), `org_role` (ANNOUNCER|PUBLISHER), `release_edition_key` (non-null short slug, e.g. "initial_release" or "gtc_2025").
   NOTE on developed_by vs released_by: When an org announces/launches a product/model, emit `released_by`; when an org builds/creates it, emit `developed_by`. Both may be emitted if the article explicitly states both.
5. integrated_into (AI_Model|Product|Software -> Product|Software|Platform): Effective, asserted integration between named endpoints only (exclude planned/rumored claims).
6. acquired_by (Organization|Product -> Organization): Subject was acquired by Object.
7. version_of (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is a version/variant of Object.
8. succeeded_by (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is succeeded/replaced by Object.
9. partners_with (Organization -> Organization): Symmetric partnership/collaboration (completed or officially announced).
10. invested_in (Organization|Person -> Organization): Financial investment or equity purchase.
11. based_on (AI_Model|Product|Software -> AI_Model|Software): Subject is built/trained/based on Object.

STRICT EVIDENCE QUOTE & CANONICAL NAMING RULES:
- `evidence_quote` MUST be ONE SINGLE CONTIGUOUS substring copied CHARACTER-FOR-CHARACTER from the Vietnamese article.
- NEVER use "..." (ellipsis) to join separate sentences.
- NEVER translate, paraphrase, or alter ANY Vietnamese word in `evidence_quote`.
- Use ONE consistent canonical name per entity within the article (do not split the same model into two names like "Nvidia GR00T N1" and "Isaac GR00T N1").
- Use ONLY named entities explicitly mentioned in the article (NO pronouns, NO generic nouns).
- Do NOT extract rumors, unconfirmed leaks, or hypothetical plans.
- Return ONLY a single valid JSON object (no markdown fences) with key `claims`: a list of objects with keys:
  `subject`, `subject_type`, `relation_id`, `object`, `object_type`, `evidence_quote`, `attributes`.
- If the article has no valid Ontology 2.0 claims, return `{"claims": []}`.

ARTICLE:
__ARTICLE__
"""

PROMPT_TEMPLATE_V4 = """You are a precise Vietnamese information extraction system for an AI & Technology Knowledge Graph (Ontology 2.0).

Read the ENTIRE Vietnamese article (beginning, middle, and end) and extract ALL explicitly stated, factual (asserted) relations between NAMED entities.

ENTITY TYPE DEFINITIONS (6 — choose accurately):
- AI_Model: AI models, LLMs, VLMs, foundation models (e.g., GPT-4o, Gemini, Llama, Sora, Veo 3, V3, R1, Cosmos Reason, GR00T N1). NEVER label GPU chips or hardware as AI_Model.
- Product: Hardware, GPU chips/architectures, servers, devices, commercial products (e.g., Blackwell, Blackwell Ultra GB300, Vera Rubin, DGX, Spectrum-X, Quantum-X, iPhone).
- Software: Applications, OS, developer frameworks, libraries (e.g., Dynamo, ChatGPT app, Windows 11).
- Platform: Online platforms, ecosystems, marketplaces, social networks (e.g., App Store, YouTube, TikTok, Vibes).
- Organization: Companies, labs, research divisions, universities, agencies (e.g., OpenAI, Meta, Nvidia, DeepMind, Superintelligence Labs).
- Person: Named individuals (e.g., Sam Altman, Jensen Huang, Mark Zuckerberg).

CRITICAL DIRECTION & SUBJECT-TYPE RULES (READ CAREFULLY):
- PASSIVE VOICE DIRECTION for `released_by`, `developed_by`, `acquired_by`:
  - RIGHT: `subject="Sora" (AI_Model) --released_by--> object="OpenAI" (Organization)`
  - RIGHT: `subject="V3" (AI_Model) --released_by--> object="DeepSeek" (Organization)`
  - WRONG: `subject="OpenAI" (Organization) --released_by--> object="Sora" (AI_Model)` (NEVER put the Organization as `subject` of `released_by` or `developed_by`!)
- DO NOT FORCE INVALID SUBJECT TYPES:
  - `released_by` and `developed_by` ONLY accept `AI_Model`, `Product`, or `Software` as `subject`.
  - If the thing being launched/created is a `Platform` (e.g., Vibes) or an `Organization`/division (e.g., Superintelligence Labs), OMIT the claim completely.

ALLOWED RELATIONS & STRICT (subject_type -> object_type) + REQUIRED ATTRIBUTES (11 — Ontology 2.0):
1. is_CEO_of (Person -> Organization): Person is/was CEO of Organization.
   REQUIRED attributes: `role_qualifier` (REGULAR|CO_CEO|INTERIM), `tenure_cycle_id` (non-null string, e.g. "current" or "former_1").
2. works_at (Person -> Organization): Person works/worked/joined Organization (do NOT emit works_at if is_CEO_of is already emitted for the same pair).
3. developed_by (AI_Model|Product|Software -> Organization): Subject is developed/created by Object Organization.
   REQUIRED attributes: `event_stage` (ONGOING|COMPLETED).
4. released_by (AI_Model|Product|Software -> Organization): Subject is announced/launched by Object Organization.
   REQUIRED attributes: `event_stage` (ANNOUNCED|COMPLETED), `org_role` (ANNOUNCER|PUBLISHER), `release_edition_key` (non-null short slug, e.g. "initial_release" or "gtc_2025").
5. integrated_into (AI_Model|Product|Software -> Product|Software|Platform): Effective, asserted integration between named endpoints only (exclude planned/rumored claims).
6. acquired_by (Organization|Product -> Organization): Subject was acquired by Object Organization.
7. version_of (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is a version/variant of Object.
8. succeeded_by (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is succeeded/replaced by Object.
9. partners_with (Organization -> Organization): Symmetric partnership/collaboration (completed or officially announced).
10. invested_in (Organization|Person -> Organization): Financial investment or equity purchase.
11. based_on (AI_Model|Product|Software -> AI_Model|Software): Subject is built/trained/based on Object.

STRICT EVIDENCE QUOTE & CANONICAL NAMING RULES:
- `evidence_quote` MUST be ONE SINGLE CONTIGUOUS substring copied CHARACTER-FOR-CHARACTER from the Vietnamese article (exact punctuation, exact casing, exact Vietnamese words).
- NEVER use "..." (ellipsis) to join separate sentences.
- NEVER translate, paraphrase, or alter ANY word in `evidence_quote`.
- Use ONE consistent canonical name per entity within the article.
- Use ONLY named entities explicitly mentioned in the article (NO pronouns, NO generic nouns).
- Do NOT extract rumors, unconfirmed leaks, or hypothetical plans.
- Return ONLY a single valid JSON object (no markdown fences) with key `claims`: a list of objects with keys:
  `subject`, `subject_type`, `relation_id`, `object`, `object_type`, `evidence_quote`, `attributes`.
- If the article has no valid Ontology 2.0 claims, return `{"claims": []}`.

ARTICLE:
__ARTICLE__
"""

PROMPT_TEMPLATE_V4B = """You are a precise Vietnamese information extraction system for an AI & Technology Knowledge Graph (Ontology 2.0).

Read the ENTIRE Vietnamese article (beginning, middle, and end) and extract ALL explicitly stated, factual (asserted) relations between NAMED entities. Pay equal attention to all 11 relation types (including version_of, succeeded_by, based_on, integrated_into, partners_with, acquired_by, invested_in, works_at — not just released_by/developed_by/is_CEO_of).

ENTITY TYPES (6):
- AI_Model: AI models, LLMs, VLMs (e.g., GPT-4o, Gemini, Llama, Sora, Veo 3, V3, R1, Cosmos Reason, GR00T N1). Do not label GPU hardware/chips as AI_Model.
- Product: Hardware, GPU chips/architectures, servers, devices, commercial products (e.g., Blackwell, Vera Rubin, DGX, Spectrum-X, Quantum-X, iPhone).
- Software: Applications, OS, developer frameworks (e.g., Dynamo, ChatGPT app, Windows 11).
- Platform: Online platforms, ecosystems, social networks (e.g., App Store, YouTube, TikTok, Vibes).
- Organization: Companies, labs, divisions, agencies (e.g., OpenAI, Meta, Nvidia, DeepMind).
- Person: Named individuals (e.g., Sam Altman, Jensen Huang, Mark Zuckerberg).

ALLOWED RELATIONS & (subject_type -> object_type) + REQUIRED ATTRIBUTES (11 — Ontology 2.0):
1. is_CEO_of (Person -> Organization): Person is/was CEO of Organization.
   REQUIRED attributes: `role_qualifier` (REGULAR|CO_CEO|INTERIM), `tenure_cycle_id` (non-null string, e.g. "current" or "former_1").
2. works_at (Person -> Organization): Person works/worked/joined Organization (do not emit works_at if is_CEO_of is already emitted for the same pair).
3. developed_by (AI_Model|Product|Software -> Organization): Subject is developed/created by Object Organization (subject is the model/product/software, object is the Organization; skip if subject is Platform or Organization).
   REQUIRED attributes: `event_stage` (ONGOING|COMPLETED).
4. released_by (AI_Model|Product|Software -> Organization): Subject is announced/launched by Object Organization. Example: `subject="Sora" (AI_Model) --released_by--> object="OpenAI" (Organization)` (never put the Organization as subject; skip if subject is Platform or Organization).
   REQUIRED attributes: `event_stage` (ANNOUNCED|COMPLETED), `org_role` (ANNOUNCER|PUBLISHER), `release_edition_key` (non-null short slug, e.g. "initial_release" or "gtc_2025").
5. integrated_into (AI_Model|Product|Software -> Product|Software|Platform): Effective, asserted integration between named endpoints.
6. acquired_by (Organization|Product -> Organization): Subject was acquired by Object Organization.
7. version_of (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is a version/variant of Object (e.g., DGX Spark -> DGX, Blackwell Ultra GB300 -> Blackwell).
8. succeeded_by (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is succeeded/replaced by Object.
9. partners_with (Organization -> Organization): Symmetric partnership/collaboration (completed or officially announced).
10. invested_in (Organization|Person -> Organization): Financial investment or equity purchase.
11. based_on (AI_Model|Product|Software -> AI_Model|Software): Subject is built/trained/based on Object.

EVIDENCE QUOTE & ENTITY RULES:
- `evidence_quote` MUST be ONE SINGLE CONTIGUOUS substring copied CHARACTER-FOR-CHARACTER from the Vietnamese article (no "...", no word translation).
- Use ONE consistent canonical name per entity within the article.
- Use ONLY named entities explicitly mentioned in the article (no pronouns, no generic nouns).
- Do not extract rumors or hypothetical plans.
- Return ONLY a single valid JSON object (no markdown fences) with key `claims`: a list of objects with keys:
  `subject`, `subject_type`, `relation_id`, `object`, `object_type`, `evidence_quote`, `attributes`.
- If the article has no valid Ontology 2.0 claims, return `{"claims": []}`.

ARTICLE:
__ARTICLE__
"""

PROMPT_TEMPLATE_V5 = """You are a precise Vietnamese information extraction system for an AI & Technology Knowledge Graph (Ontology 2.0).

Read the ENTIRE Vietnamese article thoroughly (title, lead, middle, and closing paragraphs) and extract ALL explicitly stated, factual (asserted) relations between NAMED entities. Pay equal attention to all 11 relation types — do NOT stop after extracting only 2–3 main facts.

ENTITY TYPES (6):
- AI_Model: Named AI models, LLMs, VLMs (e.g., GPT-4o, Gemini, Llama, Sora, Veo 3). Do not label GPU hardware/chips as AI_Model.
- Product: Named hardware, GPU chips/architectures, servers, devices, commercial products (e.g., Blackwell, DGX, iPhone).
- Software: Named applications, OS, tools, developer frameworks (e.g., ChatGPT app, Windows 11).
- Platform: Named online platforms, ecosystems, social networks (e.g., App Store, YouTube, TikTok).
- Organization: Named companies, labs, divisions, media outlets, agencies (e.g., OpenAI, Meta, Nvidia, DeepMind).
- Person: Named individuals (e.g., Sam Altman, Jensen Huang, Mark Zuckerberg).

ALLOWED RELATIONS & (subject_type -> object_type) + REQUIRED ATTRIBUTES (11 — Ontology 2.0):
1. is_CEO_of (Person -> Organization): Person is/was CEO ("CEO", "Tổng giám đốc", "Giám đốc điều hành") of Organization.
   REQUIRED attributes: `role_qualifier` (REGULAR|CO_CEO|INTERIM), `tenure_cycle_id` (non-null string, e.g. "current" or "former_1").
2. works_at (Person -> Organization): Person works/worked/joined/left Organization, including ALL named non-CEO roles in Vietnamese: nhà sáng lập/đồng sáng lập (co-founder), giám đốc bộ phận, phó chủ tịch, trưởng nhóm, người đứng đầu, kỹ sư, nhà nghiên cứu, phát ngôn viên, đại diện, người dẫn chương trình của tổ chức, hoặc cựu nhân sự ("rời [Org]", "từng làm việc tại [Org]"). Do NOT emit works_at if is_CEO_of is already emitted for the same (Person, Organization) pair.
3. developed_by (AI_Model|Product|Software -> Organization): Subject is developed/created/owned by Object Organization — including concise Vietnamese possessive/list forms ("X của Y", "Y có các mô hình X1, X2", "X do Y phát triển/tạo ra"). Subject is the model/product/software, Object is the Organization (skip if subject is Platform or Organization).
   REQUIRED attributes: `event_stage` (ONGOING|COMPLETED).
4. released_by (AI_Model|Product|Software -> Organization): Subject is publicly announced/launched/introduced/released ("ra mắt", "công bố", "giới thiệu", "tung ra", "phát hành") by Object Organization. Do NOT emit released_by for mere ownership ("X của Y") without a launch/announcement event — use developed_by instead.
   REQUIRED attributes: `event_stage` (ANNOUNCED|COMPLETED), `org_role` (ANNOUNCER|PUBLISHER), `release_edition_key` (non-null short slug, e.g. "initial_release").
5. integrated_into (AI_Model|Product|Software -> Product|Software|Platform): Effective, asserted integration between named endpoints — including Vietnamese patterns "đưa X vào Y", "X tích hợp trong/vào Y", "Y trang bị/sử dụng chip/công cụ/mô hình X". Use the exact named target mentioned in the sentence; exclude rumors or hypothetical plans.
6. acquired_by (Organization|Product -> Organization): Subject was acquired by Object Organization.
7. version_of (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is a version/variant of Object.
8. succeeded_by (AI_Model|Product|Software -> AI_Model|Product|Software): Subject is succeeded/replaced by Object.
9. partners_with (Organization -> Organization): Symmetric partnership/collaboration (completed or officially announced).
10. invested_in (Organization|Person -> Organization): Financial investment or equity purchase.
11. based_on (AI_Model|Product|Software -> AI_Model|Software): Subject is built/trained/based on Object.

STRICT EVIDENCE QUOTE & ANTI-NOISE RULES:
- `evidence_quote` MUST be ONE SINGLE CONTIGUOUS substring copied CHARACTER-FOR-CHARACTER from the Vietnamese article (no "...", no word translation).
- NEVER emit a self-loop where `subject` and `object` refer to the same entity (`subject != object`).
- NEVER use generic unnamed nouns (e.g., "chip 0,7 nm", "ứng dụng quảng cáo", "công ty này", "ông"). Use ONLY named entities explicitly mentioned in the article.
- Use ONE consistent canonical name per entity within the article.
- Do not extract rumors or unconfirmed leaks.
- Return ONLY a single valid JSON object (no markdown fences) with key `claims`: a list of objects with keys:
  `subject`, `subject_type`, `relation_id`, `object`, `object_type`, `evidence_quote`, `attributes`.
- If the article has no valid Ontology 2.0 claims, return `{"claims": []}`.

ARTICLE:
__ARTICLE__
"""

PROMPTS = {
    "v1": PROMPT_TEMPLATE_V1,
    "v2": PROMPT_TEMPLATE_V2,
    "v3": PROMPT_TEMPLATE_V3,
    "v4": PROMPT_TEMPLATE_V4,
    "v4b": PROMPT_TEMPLATE_V4B,
    "v5": PROMPT_TEMPLATE_V5,
}

ONTOLOGY_2_0_RULES: dict[str, tuple[set[str], set[str], set[str]]] = {
    "developed_by": ({"AI_Model", "Product", "Software"}, {"Organization"}, {"event_stage"}),
    "released_by": ({"AI_Model", "Product", "Software"}, {"Organization"}, {"event_stage", "org_role", "release_edition_key"}),
    "is_CEO_of": ({"Person"}, {"Organization"}, {"role_qualifier", "tenure_cycle_id"}),
    "integrated_into": ({"AI_Model", "Product", "Software"}, {"Product", "Software", "Platform"}, set()),
    "acquired_by": ({"Organization", "Product"}, {"Organization"}, set()),
    "version_of": ({"AI_Model", "Product", "Software"}, {"AI_Model", "Product", "Software"}, set()),
    "succeeded_by": ({"AI_Model", "Product", "Software"}, {"AI_Model", "Product", "Software"}, set()),
    "partners_with": ({"Organization"}, {"Organization"}, set()),
    "invested_in": ({"Organization", "Person"}, {"Organization"}, set()),
    "based_on": ({"AI_Model", "Product", "Software"}, {"AI_Model", "Software"}, set()),
    "works_at": ({"Person"}, {"Organization"}, set()),
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--ontology", type=Path, default=DEFAULT_ONTOLOGY)
    parser.add_argument("--dev-dir", type=Path, default=DEFAULT_DEV_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--prompt-version", choices=["v1", "v2", "v3", "v4", "v4b"], default="v4b")
    parser.add_argument("--extra-expansion-articles", type=int, default=0)
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not set in os.environ (never read .env in code).")

    entity_types, relations = _parse_ontology(args.ontology.read_text(encoding="utf-8"))
    allowed_relations = set(relations)
    allowed_entities = set(entity_types)

    template = PROMPTS[args.prompt_version]
    prompt_ver_label = f"s49-dev10-{args.prompt_version}"

    args.out_dir.mkdir(parents=True, exist_ok=True)
    prompt_path = args.out_dir / f"prompt_dev10_{args.prompt_version}.txt"
    prompt_path.write_text(template, encoding="utf-8")
    prompt_sha256 = hashlib.sha256(template.encode("utf-8")).hexdigest()

    dev_files = sorted(args.dev_dir.glob("D*.txt"))
    if len(dev_files) != 10:
        raise SystemExit(f"Expected 10 Dev articles in {args.dev_dir}, found {len(dev_files)}")

    article_items: list[tuple[str, str]] = [(p.stem, p.read_text(encoding="utf-8")) for p in dev_files]
    if args.extra_expansion_articles > 0:
        from expansion_parsers import parse_genk_v1, parse_vietnamnet_v1

        exp_ws = ROOT / "outputs/s43_expansion_20261207/workspace"
        attempts = [
            json.loads(line)
            for line in (exp_ws / "attempts.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        half = args.extra_expansion_articles // 2
        counts = {"genk_ai_tech": 0, "vietnamnet_congnghe": 0}
        targets = {"genk_ai_tech": half, "vietnamnet_congnghe": args.extra_expansion_articles - half}
        for rec in attempts:
            sid = rec.get("source_id")
            if sid not in targets or counts[sid] >= targets[sid] or not rec.get("parser_pass"):
                continue
            blob = exp_ws / "raw_blobs" / f"{rec['raw_blob_sha256']}.bin"
            if not blob.is_file():
                continue
            html_txt = blob.read_bytes().decode("utf-8", errors="replace")
            parsed_doc = (parse_genk_v1 if sid == "genk_ai_tech" else parse_vietnamnet_v1)(html_txt, rec["url"])
            counts[sid] += 1
            prefix = "EXP_GK" if sid == "genk_ai_tech" else "EXP_VNN"
            article_items.append((f"{prefix}_{counts[sid]:02d}", parsed_doc["body_text"]))
            if sum(counts.values()) >= args.extra_expansion_articles:
                break

    cache_dir = args.out_dir / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    log_path = args.out_dir / "call_log.jsonl"

    per_article: list[dict[str, Any]] = []
    rel_counter: collections.Counter[str] = collections.Counter()
    total_prompt_tokens = 0
    total_output_tokens = 0
    total_claims = 0
    total_span_ok = 0
    total_schema_ok = 0
    total_strict_ok = 0
    ontology_violations: list[dict[str, Any]] = []
    terminal_errors = 0

    for art_id, article_text in article_items:
        prompt = template.replace("__ARTICLE__", article_text)
        cache_key = hashlib.sha256(
            json.dumps(
                {"provider": "google_generative_language", "model": args.model, "prompt": prompt},
                sort_keys=True,
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()
        cache_path = cache_dir / f"{cache_key}.json"

        try:
            if cache_path.is_file():
                raw_response = json.loads(cache_path.read_text(encoding="utf-8"))["raw_response"]
                http_status = 200
                cache_hit = True
            else:
                http_status, raw_response = _call_google_api(
                    model_id=args.model, prompt=prompt, api_key=api_key
                )
                cache_hit = False
                cache_path.write_text(
                    json.dumps(
                        {
                            "cache_key": cache_key,
                            "model_id": args.model,
                            "prompt_version": prompt_ver_label,
                            "recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                            "raw_response": raw_response,
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                time.sleep(0.5)

            candidates = raw_response.get("candidates") or []
            text_out = ""
            if candidates:
                parts = (candidates[0].get("content") or {}).get("parts") or []
                text_out = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
            parsed = _extract_json_object(text_out)
            claims = parsed.get("claims") if isinstance(parsed, dict) else []
            if not isinstance(claims, list):
                claims = []

            span_ok = 0
            schema_ok = 0
            strict_ok = 0
            for c in claims:
                if not isinstance(c, dict):
                    continue
                q = c.get("evidence_quote")
                if isinstance(q, str) and q and q in article_text:
                    span_ok += 1
                rel = c.get("relation_id")
                st = c.get("subject_type")
                ot = c.get("object_type")
                attrs = c.get("attributes") if isinstance(c.get("attributes"), dict) else {}
                if rel in allowed_relations and st in allowed_entities and ot in allowed_entities:
                    schema_ok += 1
                    rel_counter[rel] += 1
                    s_ok, o_ok, req_attrs = ONTOLOGY_2_0_RULES[rel]
                    missing_attrs = [k for k in req_attrs if not attrs.get(k)]
                    if st in s_ok and ot in o_ok and not missing_attrs:
                        strict_ok += 1
                    else:
                        ontology_violations.append({
                            "article_id": art_id,
                            "claim": f"{c.get('subject')}[{st}] --{rel}--> {c.get('object')}[{ot}]",
                            "domain_ok": st in s_ok,
                            "range_ok": ot in o_ok,
                            "missing_attrs": missing_attrs,
                        })

            usage = raw_response.get("usageMetadata") or {}
            pt = int(usage.get("promptTokenCount") or 0)
            ot_tok = int(usage.get("candidatesTokenCount") or 0)
            total_prompt_tokens += pt
            total_output_tokens += ot_tok
            total_claims += len(claims)
            total_span_ok += span_ok
            total_schema_ok += schema_ok
            total_strict_ok += strict_ok

            rec = {
                "article_id": art_id,
                "http_status": http_status,
                "cache_hit": cache_hit,
                "cache_key": cache_key,
                "prompt_tokens": pt,
                "output_tokens": ot_tok,
                "claims_count": len(claims),
                "span_verified_count": span_ok,
                "schema_valid_count": schema_ok,
                "strict_ontology_valid_count": strict_ok,
                "error": None,
            }
        except Exception as exc:  # noqa: BLE001
            terminal_errors += 1
            rec = {
                "article_id": art_id,
                "http_status": None,
                "cache_hit": False,
                "cache_key": cache_key,
                "prompt_tokens": 0,
                "output_tokens": 0,
                "claims_count": 0,
                "span_verified_count": 0,
                "schema_valid_count": 0,
                "error": str(exc),
            }

        per_article.append(rec)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {
                        "recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                        "provider": "google_generative_language",
                        "model_id": args.model,
                        "prompt_version": prompt_ver_label,
                        "is_smoke_test": False,
                        **rec,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )

    summary = {
        "model_id": args.model,
        "prompt_version": prompt_ver_label,
        "prompt_sha256": prompt_sha256,
        "dev_articles_count": len(article_items),
        "terminal_errors": terminal_errors,
        "total_claims": total_claims,
        "claims_per_article": round(total_claims / len(article_items), 2),
        "span_verified_count": total_span_ok,
        "span_verified_rate": round(total_span_ok / total_claims, 4) if total_claims else 0.0,
        "schema_valid_count": total_schema_ok,
        "schema_valid_rate": round(total_schema_ok / total_claims, 4) if total_claims else 0.0,
        "strict_ontology_valid_count": total_strict_ok,
        "strict_ontology_valid_rate": round(total_strict_ok / total_claims, 4) if total_claims else 0.0,
        "ontology_violations_count": len(ontology_violations),
        "ontology_violations": ontology_violations,
        "total_prompt_tokens": total_prompt_tokens,
        "total_output_tokens": total_output_tokens,
        "relation_counts": dict(rel_counter.most_common()),
        "per_article": per_article,
    }
    report_path = args.out_dir / f"step2_dev{len(article_items)}_{args.prompt_version}_report.json"
    report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_article"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
