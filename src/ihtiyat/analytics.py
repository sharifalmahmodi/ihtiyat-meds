"""Shortage-landscape analytics over an openFDA snapshot."""
from __future__ import annotations

import statistics
from collections import Counter
from datetime import datetime


def landscape(records, as_of="12/20/2026"):
    """Counts a planner actually asks for: how much is unavailable, in
    what forms, for what stated reasons, and how long listings persist."""
    current = [r for r in records if r.get("status") == "Current"]
    discontinued = [r for r in records
                    if r.get("status") == "To Be Discontinued"]
    availability = Counter()
    for r in current:
        text = (r.get("availability") or "").lower()
        if "unavailable" in text:
            availability["unavailable"] += 1
        elif "limited" in text:
            availability["limited"] += 1
        elif "available" in text:
            availability["available"] += 1
        else:
            availability["unstated"] += 1
    forms = Counter(r.get("dosage_form") or "unstated" for r in current)
    categories = Counter(cat for r in current
                         for cat in r.get("therapeutic_category") or [])
    reasons = Counter(r.get("shortage_reason") or "unstated"
                      for r in records if r.get("shortage_reason"))
    ref = datetime.strptime(as_of, "%m/%d/%Y")
    ages = []
    for r in current:
        try:
            posted = datetime.strptime(r["initial_posting_date"], "%m/%d/%Y")
        except (KeyError, ValueError):
            continue
        ages.append((ref - posted).days)
    return {
        "records": len(records),
        "current_listings": len(current),
        "to_be_discontinued": len(discontinued),
        "availability": dict(availability),
        "unavailable_or_limited_share": round(
            (availability["unavailable"] + availability["limited"])
            / max(1, len(current)), 4),
        "top_dosage_forms": forms.most_common(8),
        "top_therapeutic_categories": categories.most_common(10),
        "stated_reasons": reasons.most_common(10),
        "listing_age_days": {
            "median": statistics.median(ages) if ages else None,
            "p90": (sorted(ages)[int(0.9 * (len(ages) - 1))]
                    if ages else None),
            "max": max(ages) if ages else None,
        },
    }
