"""Ingest openFDA NDC directory + drug-shortages snapshots, and facility
formulary CSVs.  Everything is local-file based: a facility with no
internet can carry the two JSON snapshots in on a USB stick.
"""
from __future__ import annotations

import csv
import json
import statistics
from collections import Counter, defaultdict

from .domain import FormularyItem, Substance, line_keys


def load_ndc_substances(ndc_path):
    """Aggregate finished single-ingredient human products by substance."""
    with open(ndc_path, encoding="utf-8") as fh:
        records = json.load(fh)["results"]
    agg = {}
    for r in records:
        if r.get("product_type") not in ("HUMAN PRESCRIPTION DRUG",
                                         "HUMAN OTC DRUG"):
            continue
        if not r.get("finished"):
            continue
        ingredients = r.get("active_ingredients") or []
        if len(ingredients) != 1:
            continue
        name = ingredients[0]["name"].upper().strip()
        s = agg.setdefault(name, {
            "labelers": Counter(), "products": 0, "forms": set(),
            "routes": set(), "rx": 0, "anda": 0, "years": []})
        s["labelers"][(r.get("labeler_name") or "").upper()] += 1
        s["products"] += 1
        s["forms"].add(r.get("dosage_form") or "")
        s["routes"].update(r.get("route") or [])
        s["rx"] += r["product_type"] == "HUMAN PRESCRIPTION DRUG"
        s["anda"] += r.get("marketing_category") == "ANDA"
        start = r.get("marketing_start_date") or ""
        if len(start) == 8 and start[:4].isdigit():
            s["years"].append(int(start[:4]))
    substances = []
    for name, s in sorted(agg.items()):
        total = s["products"]
        hhi = sum((c / total) ** 2 for c in s["labelers"].values())
        substances.append(Substance(
            name=name, n_labelers=len(s["labelers"]), n_products=total,
            hhi=hhi,
            injectable=any("INJECT" in f for f in s["forms"]),
            rx_share=s["rx"] / total, anda_share=s["anda"] / total,
            n_forms=len(s["forms"]), n_routes=len(s["routes"]),
            median_marketing_year=(statistics.median(s["years"])
                                   if s["years"] else 2015.0),
            top_labeler=s["labelers"].most_common(1)[0][0].title()))
    return substances


def load_shortages(shortage_paths):
    """Return (records, current_substances, unavailable_substances)."""
    records = []
    for path in shortage_paths:
        with open(path, encoding="utf-8") as fh:
            records += json.load(fh)["results"]
    current, unavailable = set(), set()
    for r in records:
        if r.get("status") != "Current":
            continue
        availability = (r.get("availability") or "").lower()
        for name in (r.get("openfda") or {}).get("substance_name") or []:
            current.add(name.upper())
            if "unavailable" in availability or "limited" in availability:
                unavailable.add(name.upper())
    return records, current, unavailable


def attach_shortage_labels(substances, current, unavailable):
    for sub in substances:
        sub.in_current_shortage = sub.name in current
        sub.unavailable_or_limited = sub.name in unavailable
    return substances


def load_formulary_csv(path):
    """Facility formulary: name,demand_per_day,unit_cost,shelf_life_days,
    current_stock_days,fragility,supplier,criticality,line_id (optional
    columns may be omitted).  Repeated names are distinct stock lines
    (strengths/forms); line_id, when given, must be unique.
    """
    items = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            item = FormularyItem(
                name=row["name"].strip(),
                demand_per_day=float(row["demand_per_day"]),
                unit_cost=float(row["unit_cost"]),
                shelf_life_days=float(row["shelf_life_days"]),
                current_stock_days=float(row.get("current_stock_days") or 0),
                fragility=float(row.get("fragility") or 0.05),
                supplier=(row.get("supplier") or "").strip(),
                criticality=float(row.get("criticality") or 1.0),
                line_id=(row.get("line_id") or "").strip())
            item.validate()
            items.append(item)
    if not items:
        raise ValueError("formulary CSV has no rows")
    line_keys(items)  # refuse duplicate explicit line_id early
    return items


def substances_to_csv(substances, path):
    fields = ["name", "n_labelers", "n_products", "hhi",
              "effective_suppliers", "injectable", "rx_share", "anda_share",
              "n_forms", "n_routes", "median_marketing_year",
              "in_current_shortage", "unavailable_or_limited", "top_labeler"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for sub in substances:
            row = sub.to_dict()
            writer.writerow({f: row[f] for f in fields})
