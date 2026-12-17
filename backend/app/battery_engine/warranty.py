"""Warranty intelligence — preliminary platform assessment only.

The manufacturer makes the final warranty decision; this engine evaluates
available evidence against stored manufacturer terms and flags missing
information explicitly.
"""
from datetime import datetime, timezone


def _utc(dt):
    return dt if dt and not dt.tzinfo else dt


def _aware(dt):
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def evaluate_warranty(warranty, soh_result: dict, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    missing: list[str] = []
    if warranty is None:
        return {"eligibility_status": "no_warranty_on_record",
                "capacity_retention_threshold": 70.0,
                "missing_information": ["Warranty registration"],
                "current_estimated_soh": soh_result.get("soh_percent")}

    start, end = _aware(warranty.warranty_start), _aware(warranty.warranty_end)
    soh = soh_result.get("soh_percent")
    threshold = warranty.capacity_retention_threshold or 70.0

    if end is None:
        missing.append("Warranty expiration date")
    if soh is None:
        missing.append("Battery health assessment")

    in_period = end is not None and now <= end
    if not in_period and end is not None:
        status = "expired"
    elif missing:
        status = "incomplete_information"
    elif soh is not None and soh < threshold:
        status = "potentially_eligible"   # capacity below retention threshold in-period
    else:
        status = "within_terms_no_claim_basis"

    return {
        "warranty_start": start,
        "warranty_end": end,
        "coverage": warranty.coverage,
        "capacity_retention_threshold": threshold,
        "current_estimated_soh": soh,
        "eligibility_status": status,
        "missing_information": missing,
    }
