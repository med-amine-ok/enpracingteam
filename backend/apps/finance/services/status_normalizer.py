"""
Normalization table mapping raw French sponsorship-status variants & typos from the
ENP Racing Team 2027 budget workbook to canonical `BudgetSponsorshipStatus` enum values.

Assumption on Row 25 ("Sécuriser", 200,856 DA):
  Excel H125 uses `SUMIFS(..., "Sécurisé*")` which yields 5,058,072 DA and EXCLUDES
  "Sécuriser" (French infinitive = "to secure"). Mapping "Sécuriser" -> `to_confirm`
  (while preserving `status_raw="Sécuriser"`) replicates Excel H125 to the exact DA.
"""
from __future__ import annotations

import re
import unicodedata

from apps.finance.models import BudgetSponsorshipStatus

# Explicit mapping for all 20 raw variants found in "BOM IC + EV" (col K).
# Keys are normalized via `_canon()` (trimmed, whitespace/dash-collapsed, lowercase).
RAW_STATUS_MAP: dict[str, str] = {
    # Secured (French labels start with "Sécurisé" -> counted in secured_amount)
    "sécurisé (dossier fourni)": BudgetSponsorshipStatus.SECURED_FILE,
    "sécurisé": BudgetSponsorshipStatus.SECURED,
    # Estimates
    "estimation": BudgetSponsorshipStatus.ESTIMATE,
    "estimation à confirmer": BudgetSponsorshipStatus.ESTIMATE,
    # To build / manufacture
    "à fabriquer": BudgetSponsorshipStatus.TO_BUILD,
    "à fabriquer / devis": BudgetSponsorshipStatus.TO_BUILD,
    "estimation - à fabriquer": BudgetSponsorshipStatus.TO_BUILD,
    # To fund (includes sheet typo "A financier")
    "à financer": BudgetSponsorshipStatus.TO_FUND,
    "à financer / devis": BudgetSponsorshipStatus.TO_FUND,
    "a financier": BudgetSponsorshipStatus.TO_FUND,
    "a financer": BudgetSponsorshipStatus.TO_FUND,
    "non sécurisé - à financer": BudgetSponsorshipStatus.TO_FUND,
    # Unsecured variants
    "non sécurisé": BudgetSponsorshipStatus.UNSECURED,
    "non sécurisé - devis requis": BudgetSponsorshipStatus.UNSECURED,
    "non sécurisé - devis fabricant": BudgetSponsorshipStatus.UNSECURED,
    "non sécurisé - prix web": BudgetSponsorshipStatus.UNSECURED,
    "non sécurisé - prix indicatif": BudgetSponsorshipStatus.UNSECURED,
    "non sécurisé - prix fabricant": BudgetSponsorshipStatus.UNSECURED,
    # To confirm (includes Row 25 "Sécuriser" and Row 69 blank)
    "à confirmer": BudgetSponsorshipStatus.TO_CONFIRM,
    "a confirmer": BudgetSponsorshipStatus.TO_CONFIRM,
    "sécuriser": BudgetSponsorshipStatus.TO_CONFIRM,
    "": BudgetSponsorshipStatus.TO_CONFIRM,
}

VALID_STATUS_VALUES: frozenset[str] = frozenset(BudgetSponsorshipStatus.values)
STATUS_LABELS: dict[str, str] = {code: str(label) for code, label in BudgetSponsorshipStatus.choices}


def _canon(text: str) -> str:
    s = unicodedata.normalize("NFKC", text).strip().lower()
    s = re.sub(r"\s*[–—−-]\s*", " - ", s)
    s = re.sub(r"\s+", " ", s)
    return s


def normalize_sponsorship_status(raw: str | None) -> tuple[str, str]:
    """
    Return `(normalized_enum, cleaned_raw)`.
    Accepts either an already-valid enum value (e.g. "secured_file") or any raw
    French status label / variant / typo from the spreadsheet.
    """
    cleaned = (raw or "").strip()
    if cleaned in VALID_STATUS_VALUES:
        return cleaned, STATUS_LABELS[cleaned]

    key = _canon(cleaned)
    if key in RAW_STATUS_MAP:
        return RAW_STATUS_MAP[key], cleaned

    if key.startswith("sécurisé") and "dossier" in key:
        return BudgetSponsorshipStatus.SECURED_FILE, cleaned
    if key.startswith("sécurisé"):
        return BudgetSponsorshipStatus.SECURED, cleaned
    if "fabriquer" in key:
        return BudgetSponsorshipStatus.TO_BUILD, cleaned
    if "financer" in key or "financier" in key:
        return BudgetSponsorshipStatus.TO_FUND, cleaned
    if key.startswith("non sécurisé") or key.startswith("non securise"):
        return BudgetSponsorshipStatus.UNSECURED, cleaned
    if key.startswith("estimation"):
        return BudgetSponsorshipStatus.ESTIMATE, cleaned
    if "confirmer" in key:
        return BudgetSponsorshipStatus.TO_CONFIRM, cleaned

    return BudgetSponsorshipStatus.TO_CONFIRM, cleaned
