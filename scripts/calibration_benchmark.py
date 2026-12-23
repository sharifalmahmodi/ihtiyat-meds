#!/usr/bin/env python3
"""Scenario-calibration audit: does each line's marginal interruption
probability equal its fragility p, as the scenario engine claims?

Before 0.2.0 one supplier shock at correlation*mean(p) hit ALL of a
supplier's lines, so a low-fragility line sharing a supplier with
fragile lines was over-hit and the most fragile line under-hit.
0.2.0 uses nested supplier severity (shared uniform, per-line
threshold correlation*p_i): marginal exactly p, joint hits still
positively correlated. This script measures both constructions
analytically and empirically; the old construction is re-implemented
here for the before/after record. Writes docs/scenario-calibration.json.
"""
import csv
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ihtiyat.domain import FormularyItem
from ihtiyat.ihtiyat import generate_scenarios

CORR = 0.6
N_EMP = 200_000


def analytic_marginal_old(items, corr=CORR):
    groups = defaultdict(list)
    for it in items:
        groups[it.supplier].append(it.fragility)
    out = []
    for it in items:
        q = corr * statistics.mean(groups[it.supplier]) if it.supplier else 0.0
        q_sup = corr * it.fragility if it.supplier else 0.0
        p_idio = max(0.0, (it.fragility - q_sup) / max(1e-9, 1.0 - q_sup))
        out.append(q + (1.0 - q) * p_idio)
    return out


def empirical(items, n=N_EMP, seed=7):
    scenarios = generate_scenarios(items, n_scenarios=n, seed=seed)
    rates = [sum(1 for s in scenarios if i in s) / n for i in range(len(items))]
    # Joint-hit lift for same-supplier pairs vs independent product.
    lifts = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if items[i].supplier and items[i].supplier == items[j].supplier:
                joint = sum(1 for s in scenarios if i in s and j in s) / n
                lifts.append(joint / (rates[i] * rates[j]))
    return rates, (statistics.median(lifts) if lifts else None)


def load_example():
    path = Path(__file__).resolve().parents[1] / "examples" / "formulary_example.csv"
    items = []
    for r in csv.DictReader(open(path)):
        items.append(FormularyItem(
            name=r["name"], demand_per_day=float(r["demand_per_day"]),
            unit_cost=float(r["unit_cost"]),
            shelf_life_days=float(r["shelf_life_days"]),
            current_stock_days=float(r["current_stock_days"]),
            fragility=float(r["fragility"]), supplier=r["supplier"],
            criticality=float(r["criticality"])))
    return items


def summarise(items, label):
    old = analytic_marginal_old(items)
    rates, lift = empirical(items)
    dev_old = [abs(m - it.fragility) for m, it in zip(old, items)]
    dev_new = [abs(r - it.fragility) for r, it in zip(rates, items)]
    return {
        "label": label, "lines": len(items), "correlation": CORR,
        "old_mean_abs_deviation": round(statistics.mean(dev_old), 4),
        "old_max_abs_deviation": round(max(dev_old), 4),
        "new_empirical_mean_abs_deviation": round(statistics.mean(dev_new), 4),
        "new_empirical_max_abs_deviation": round(max(dev_new), 4),
        "empirical_scenarios": N_EMP,
        "same_supplier_median_joint_hit_lift_vs_independent": round(lift, 3) if lift else None,
        "worst_old_line": {
            "name": items[dev_old.index(max(dev_old))].name,
            "fragility": items[dev_old.index(max(dev_old))].fragility,
            "old_marginal": round(old[dev_old.index(max(dev_old))], 4),
        },
    }


def main(out="docs/scenario-calibration.json"):
    example = load_example()
    stress = [FormularyItem(name=f"stress-{i}", demand_per_day=1, unit_cost=1,
                            shelf_life_days=365, current_stock_days=0,
                            fragility=p, supplier="X", criticality=1)
              for i, p in enumerate([0.05, 0.5, 0.05, 0.5])]
    result = {
        "question": "does marginal interruption probability equal fragility p?",
        "old_construction": "one supplier shock at correlation*mean(p), all lines hit",
        "new_construction": "nested supplier severity: shared U_sup, line hit iff U_sup < correlation*p_i",
        "example_formulary": summarise(example, "examples/formulary_example.csv"),
        "heterogeneous_stress_disclosed_synthetic": summarise(
            stress, "one supplier, p in {0.05, 0.5}"),
    }
    Path(out).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
