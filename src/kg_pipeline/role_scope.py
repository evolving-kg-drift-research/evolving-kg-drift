"""Readiness only. Role evidence never mutates an assertion or a previously accepted fact."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

VERSION = "role_scope_local_v3"
RELATIONS = {"works_at", "is_CEO_of"}
PAST = re.compile(
    r"(?<!kỳ )(?<!kì )\bcựu\b|\btừng (?:là|làm|công tác|giữ|đảm nhiệm)\b|\bformer\b"
)
ACTIVE = re.compile(
    r"\b(?:hiện|nay là|gia nhập|chuyển sang|đầu quân|đang làm|trở thành|bổ nhiệm)\b"
)
ROLE = re.compile(
    r"\b(?:giám đốc|ceo|cto|chủ tịch|nhân viên|lãnh đạo|kỹ sư|nhà nghiên cứu|chuyên gia|nhà khoa học|biên tập viên|quản lý|lập trình viên|từng làm|làm việc|công tác|phụ trách|trưởng|employee|director)\b"
)


def norm(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s).casefold().split())


def screen(c: dict[str, Any], temporal: dict[str, Any]) -> dict[str, Any]:
    rel = c["relation_id"]
    if rel not in RELATIONS or temporal["claim_id"] != c["claim_id"]:
        raise ValueError("Invalid role binding")
    q, org, person = map(norm, (c["evidence_quote"], c["object"], c["subject"]))
    if not all((q, org, person)):
        raise ValueError("Missing role evidence")
    tenure = norm((c.get("attributes") or {}).get("tenure_cycle_id") or "")
    former = tenure.startswith("former") or tenure == "historical"
    targets = list(re.finditer(r"(?<!\w)" + re.escape(org) + r"(?!\w)", q))
    status = temporal["assertion_status"]
    if (
        status not in {"ASSERTED", "NEGATED", "HEDGED"}
        or type(temporal["temporal_eligible"]) is not bool
    ):
        raise ValueError("Invalid Q7 or eligibility")
    eligible = status == "ASSERTED" and temporal["temporal_eligible"]
    result = dict(
        tenure=tenure or None,
        structural_former=former,
        object_absent_in_quote=not targets,
        past_role_local_flag=False,
        option1_role_gate="CONTINUE_C6" if eligible else "UPSTREAM_HOLD",
        option2_role_gate="CONTINUE_C6" if eligible else "UPSTREAM_HOLD",
        tier=0,
        reason="NO_ROLE_BLOCK" if eligible else "UPSTREAM_HOLD",
    )
    if not eligible:
        return result
    if former:
        return dict(
            result,
            tier=1,
            option2_role_gate="PENDING_REVIEW",
            reason="FORMER_HOLDER_NOT_ACTIVE_INCUMBENCY",
        )
    if not targets:
        return result
    full = re.compile(r"(?<!\w)" + re.escape(person) + r"(?!\w)")
    surname = re.escape(person.split()[-1])
    short = re.compile(r"(?:^|(?:ông|bà|anh|chị|mr|ms)\s+)" + surname + r"(?=[,\s])")
    for target in targets:
        before = re.split(
            r"[;.!?]|\b(?:nhưng|trong khi|sau đó)\b", q[: target.start()]
        )[-1].strip()
        after = re.split(r"[;.!?]", q[target.end() :])[0].strip()
        inverted = full.match(after.lstrip(" ,-–:"))
        name = list(full.finditer(before))
        if not name and " " in person:
            name = list(short.finditer(before))
        if rel == "works_at" and (
            (
                name
                and re.search(r"(?:năm|vào) (?:19|20)\d\d\b", before)
                and re.search(r"(?:thành lập|sáng lập)(?: ra)?$", before)
            )
            or (name and re.search(r"sáng lập (?:và|kiêm) cựu ceo$", before))
            or (
                after.startswith("được ")
                and full.search(after)
                and re.search(r"thành lập (?:vào )?năm \d{4}", after)
            )
        ):
            return dict(
                result,
                tier=2,
                reason="ACTIVE_TENURE_NOT_ESTABLISHED",
                option2_role_gate="PENDING_REVIEW",
            )
        if not (name or inverted):
            continue
        marks = list(PAST.finditer(before))
        if not marks:
            continue
        mark = marks[-1]
        phrase = before[mark.start() :]
        if not inverted and name:
            bridge = before[name[-1].end() : mark.start()]
            if re.search(r"\b(?:ông|bà|anh|chị)\s+\w+|\bvà\b", bridge):
                continue
        listing = rel == "works_at" and re.fullmatch(
            r"từng (?:làm(?: việc)?|công tác) (?:tại|ở|cho)(?: [\w.-]+(?:,| và))*",
            phrase,
        )
        if not listing and re.search(
            r"[,;:()–]|\bvà (?:là |từng )?(?:cựu |đồng sáng lập|nhà |kỹ sư|giám đốc|ceo|chủ tịch|nhân viên|làm|công tác)",
            phrase,
        ):
            continue
        if ACTIVE.search(phrase) or not ROLE.search(phrase):
            continue
        if rel == "is_CEO_of" and not re.search(r"\bceo\b|giám đốc điều hành", phrase):
            continue
        # Only a subject-continuing predicate can override the former title.
        continuation = re.split(r"[,;:]", after.lstrip(", "))[0]
        if re.match(
            r"^(?:(?:và|nhưng) )?(?:hiện|nay|đang)\b", continuation
        ) and re.search(
            r"\b(?:tại|ở|cho|của) (?:đây|đó|tập đoàn này|công ty này|"
            + re.escape(org)
            + r")(?!\w)",
            continuation,
        ):
            continue
        return dict(
            result,
            tier=2,
            past_role_local_flag=True,
            option2_role_gate="PENDING_REVIEW",
            reason="LOCAL_PAST_ROLE"
            if tenure != "current"
            else "CONFLICT_CURRENT_PAST",
        )
    return result
