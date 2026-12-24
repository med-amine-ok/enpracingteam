"""
Ranking confidentiality guards for operational notifications and e-mails (Option B Hardening).

Member-facing operational messages (Work Orders, Deliverables, BOM workflow,
tasks, meetings, deadline reminders, overdue warnings) must NEVER expose ranking
or FCSS scoring terminology in English, French, or Arabic.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from .models import NotificationKind as Kind

# Forbidden ranking terminology (EN / FR / AR) for operational member-facing notifications.
FORBIDDEN_RANKING_TERMS: tuple[str, ...] = (
    # English
    "score",
    "ranking",
    "points",
    "quality factor",
    "time factor",
    "earned",
    "formula",
    "penalty",
    "quality mark",
    "budget tier",
    "presence score",
    # French
    "classement",
    "note de qualité",
    "score de présence",
    "barème",
    "pénalité",
    # Arabic
    "الترتيب",
    "التصنيف",
    "علامة الجودة",
    "نقاط الجودة",
)

# Operational notification kinds strictly protected by the ranking-term guard.
RANKING_GUARDED_KINDS: frozenset[str] = frozenset(
    {
        Kind.BOM_SUBMITTED,
        Kind.BOM_APPROVED,
        Kind.BOM_CHANGES_REQUESTED,
        Kind.DELIVERABLE_REMINDER,
        Kind.DELIVERABLE_LATE,
        Kind.WORK_EVENT,
        Kind.TASK_SUBMITTED,
        Kind.TASK_VALIDATED,
        Kind.TASK_REVISION,
        Kind.MEETING_SCHEDULED,
        Kind.MEETING_UPDATED,
        Kind.MEETING_REMINDER,
    }
)


def contains_forbidden_ranking_terms(
    text: str,
    *,
    allow_phrases: Iterable[str] = (),
) -> list[str]:
    """Return any forbidden ranking terms found as whole words/phrases (case-insensitive)."""
    cleaned = (text or "").lower()
    for phrase in allow_phrases:
        token = (phrase or "").strip().lower()
        if token:
            cleaned = cleaned.replace(token, " ")
    found: list[str] = []
    for term in FORBIDDEN_RANKING_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", cleaned):
            found.append(term)
    return found


def assert_no_ranking_terms(
    text: str,
    *,
    allow_phrases: Iterable[str] = (),
    context: str = "",
) -> None:
    """Raise ValueError if any forbidden ranking terminology appears in `text`."""
    leaked = contains_forbidden_ranking_terms(text, allow_phrases=allow_phrases)
    if leaked:
        prefix = f"{context}: " if context else ""
        raise ValueError(f"{prefix}Forbidden ranking terms detected in operational notification: {', '.join(leaked)}")
