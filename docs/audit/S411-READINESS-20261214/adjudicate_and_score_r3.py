"""Record owner adjudication for R3 #18/#44, build append-only R02+1 ledger, and run D13b scoring."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))

import score_r3_d13b as scorer  # noqa: E402

OUT_DIR = ROOT / "outputs/m1_s411_r3_d13b_result_20261214"
R02_ARCH = OUT_DIR / "r3_blind_review_72_R02.jsonl"
R01_ARCH = OUT_DIR / "r3_blind_review_72_R01.jsonl"
R02_ADJ = OUT_DIR / "r3_R02_adjudicated_73.jsonl"
ADJ_LEDGER = ROOT / "decisions/s411_r3_adjudication_20261214.jsonl"
DECISION_LOG = ROOT / "decisions/decision_log.jsonl"

EXPECTED_R02_SHA = "ce86ba77d2c97e8441fd871fadd904ad6dbb1f99a3ddad478e5080c097017c7a"
EXPECTED_R01_SHA = "d068305a005457849838e8753094b782088dc3745bbb1d7da8bb15807cfceaf0"

CID_18 = "bodyvariant_c5d42a179964b1179e3a06889a96d230__c000"
CID_44 = "bodyvariant_983d32cc397dbc189e75e17babeb304f__c013"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    r02_bytes = R02_ARCH.read_bytes()
    r01_bytes = R01_ARCH.read_bytes()
    if sha256_bytes(r02_bytes) != EXPECTED_R02_SHA:
        raise ValueError("R02 archive SHA-256 mismatch")
    if sha256_bytes(r01_bytes) != EXPECTED_R01_SHA:
        raise ValueError("R01 archive SHA-256 mismatch")

    sample_rows, sample_sha, strata_by_cid, expected_quotas = scorer.load_pinned_r3_context()
    sample_by_cid = {str(r["claim_id"]): r for r in sample_rows}

    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone()
    now_utc_iso = now_utc.isoformat().replace("+00:00", "Z")
    now_local_iso = now_local.isoformat()

    adj_rows = [
        {
            "decision_id": "s411_r3_adjudication_20261214_018",
            "sample_index": 18,
            "claim_id": CID_18,
            "subject": sample_by_cid[CID_18]["subject"],
            "object": sample_by_cid[CID_18]["object"],
            "quote_sha256": sample_by_cid[CID_18]["quote_sha256"],
            "r01_action": "SUPPORTED",
            "r02_action": "REVIEW",
            "adjudicated_action": "SUPPORTED",
            "approved_by": "project_owner_via_chat",
            "recorded_at_real": now_local_iso,
            "rationale": (
                "Matches D11 R13 academic affiliation precedent (Liu Yunjie, project director and "
                "member of Chinese Academy of Engineering / CAE)."
            ),
        },
        {
            "decision_id": "s411_r3_adjudication_20261214_044",
            "sample_index": 44,
            "claim_id": CID_44,
            "subject": sample_by_cid[CID_44]["subject"],
            "object": sample_by_cid[CID_44]["object"],
            "quote_sha256": sample_by_cid[CID_44]["quote_sha256"],
            "r01_action": "SUPPORTED",
            "r02_action": "ACTIVE_TENURE_NOT_ESTABLISHED",
            "adjudicated_action": "ACTIVE_TENURE_NOT_ESTABLISHED",
            "approved_by": "project_owner_via_chat",
            "recorded_at_real": now_local_iso,
            "rationale": (
                "Article published 2025-06-01 quotes Nick Clegg's Oct 2024 event statement (8 months "
                "earlier); does not establish active tenure at article publication time."
            ),
        },
    ]
    adj_bytes = "".join(
        json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for r in adj_rows
    ).encode("utf-8")
    if ADJ_LEDGER.exists():
        raise FileExistsError(f"Adjudication ledger already exists: {ADJ_LEDGER}")
    ADJ_LEDGER.write_bytes(adj_bytes)

    r02_lines = [json.loads(line) for line in r02_bytes.decode("utf-8").splitlines() if line.strip()]
    if len(r02_lines) != 72:
        raise ValueError(f"Expected 72 R02 lines, got {len(r02_lines)}")
    prev_sha = str(r02_lines[-1]["sha256"])

    seq73_payload = {
        "sample": sample_sha,
        "sequence": 73,
        "previous": prev_sha,
        "claim_id": CID_18,
        "quote_sha256": sample_by_cid[CID_18]["quote_sha256"],
        "reviewer": "project_owner_via_chat",
        "action": "SUPPORTED",
        "reason": (
            "Phân xử ca #18 theo tiền lệ D11 R13 (Liu Yunjie, Giám đốc dự án kiêm thành viên "
            "Viện hàn lâm Kỹ thuật Trung Quốc / CAE — liên kết học thuật trực tiếp)."
        ),
        "time": now_utc_iso,
    }
    seq73_raw = json.dumps(seq73_payload, ensure_ascii=False, separators=(",", ":"))
    seq73_env = {"payload": seq73_raw, "sha256": sha256_bytes(seq73_raw.encode("utf-8"))}

    prefix_bytes = r02_bytes if r02_bytes.endswith(b"\n") else r02_bytes + b"\n"
    r02_adj_bytes = prefix_bytes + (json.dumps(seq73_env, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    R02_ADJ.write_bytes(r02_adj_bytes)

    # Run official D13b evaluation on Primary (R02 adjudicated) and Sensitivity (R01)
    r02_adj_lines = [json.loads(line) for line in r02_adj_bytes.decode("utf-8").splitlines() if line.strip()]
    r01_lines = [json.loads(line) for line in r01_bytes.decode("utf-8").splitlines() if line.strip()]

    primary = scorer.evaluate_r3_submission(
        r02_adj_lines,
        sample_rows=sample_rows,
        sample_sha256=sample_sha,
        strata_by_cid=strata_by_cid,
        expected_quotas=expected_quotas,
    )
    sensitivity = scorer.evaluate_r3_submission(
        r01_lines,
        sample_rows=sample_rows,
        sample_sha256=sample_sha,
        strata_by_cid=strata_by_cid,
        expected_quotas=expected_quotas,
    )

    primary_bytes = (json.dumps(primary, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
    sens_bytes = (json.dumps(sensitivity, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
    (OUT_DIR / "d13b_primary_R02.json").write_bytes(primary_bytes)
    (OUT_DIR / "d13b_sensitivity_R01.json").write_bytes(sens_bytes)

    # Print discordant cases on primary for transparent audit
    latest_r02: dict[str, dict[str, Any]] = {}
    for row in r02_adj_lines:
        p = json.loads(row["payload"])
        latest_r02[p["claim_id"]] = p

    discordant: list[dict[str, Any]] = []
    for idx, srow in enumerate(sample_rows, start=1):
        cid = srow["claim_id"]
        st = strata_by_cid[cid]
        act = latest_r02[cid]["action"]
        if (st.startswith("2-") and act not in scorer.TARGET_ACTIONS) or (
            st.startswith("0-") and act in scorer.TARGET_ACTIONS
        ):
            discordant.append({
                "index": idx,
                "claim_id": cid,
                "stratum": st,
                "action": act,
                "subject": srow["subject"],
                "relation": srow["relation"],
                "object": srow["object"],
                "reason": latest_r02[cid]["reason"],
            })

    (OUT_DIR / "discordant_cases_R02.json").write_text(
        json.dumps(discordant, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    # Append official verdict to decisions/decision_log.jsonl
    prior_log_bytes = DECISION_LOG.read_bytes()
    prior_log_sha = sha256_bytes(prior_log_bytes)
    decision_entry = {
        "decision_id": "s411_r3_d13b_verdict_20261214",
        "approved_by": "project_owner_via_chat",
        "recorded_at_real": now_local_iso,
        "prior_log_sha256": prior_log_sha,
        "inter_rater": {
            "independent_raters": 2,
            "primary": "R02",
            "sensitivity": "R01",
            "exact_agreement_72": "70/72",
            "adjudicated_agreement_71": "70/71",
            "cohen_kappa_71": 0.9772,
            "r01_clock_caveat": "R01 timestamps precede lock/D13b even after +3600s offset; kept for sensitivity only.",
        },
        "adjudication_ledger": "decisions/s411_r3_adjudication_20261214.jsonl",
        "adjudication_ledger_sha256": sha256_bytes(adj_bytes),
        "r02_original_sha256": EXPECTED_R02_SHA,
        "r01_original_sha256": EXPECTED_R01_SHA,
        "r02_adjudicated_73_sha256": sha256_bytes(r02_adj_bytes),
        "d13b_primary_sha256": sha256_bytes(primary_bytes),
        "d13b_sensitivity_sha256": sha256_bytes(sens_bytes),
        "primary_verdict": primary["verdict"],
        "sensitivity_verdict": sensitivity["verdict"],
        "tier2_summary": primary.get("arms", {}).get("tier2"),
        "tier0_summary": primary.get("arms", {}).get("tier0"),
        "tier2_breaches": primary.get("tier2_breaches", []),
        "concurrent_tier0_breaches": primary.get("concurrent_tier0_breaches", []),
        "scope": (
            "R3 D13b blind evaluation verdict only. No redraw or v4. No modification to "
            "role_scope_local_v3, Stage 4.9, or Stage 4.10. Stage 4.11 Production remains "
            "BLOCKED pending R4 implementation and explicit approval."
        ),
    }
    line_bytes = (json.dumps(decision_entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    with DECISION_LOG.open("ab") as fh:
        fh.write(line_bytes)

    print(
        json.dumps(
            {
                "primary_verdict": primary["verdict"],
                "sensitivity_verdict": sensitivity["verdict"],
                "tier2": primary.get("arms", {}).get("tier2"),
                "tier0": primary.get("arms", {}).get("tier0"),
                "tier2_breaches": primary.get("tier2_breaches"),
                "concurrent_tier0_breaches": primary.get("concurrent_tier0_breaches"),
                "discordant_count": len(discordant),
            },
            indent=2,
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
