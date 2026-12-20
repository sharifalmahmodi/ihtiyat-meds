"""Reproduce docs/evaluation.json from downloaded openFDA snapshots.

Usage: python scripts/evaluate.py <data_dir> [out_json]
data_dir must contain drug-ndc-0001-of-0001.json and shortages-*.json
(see scripts/fetch_openfda.py).  The formulary used for the IHTIYAT
backtest is built from real scored substances (names, fragility, top
labeler as supplier); demand, unit cost, shelf life and criticality are
modelled planning parameters, seeded and disclosed in the output --
they are not observed facility data.
"""
import glob
import json
import math
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ihtiyat.analytics import landscape
from ihtiyat.domain import FormularyItem
from ihtiyat.fragility import (FragilityModel, adapted_fragility_index, auc,
                               cross_validated_auc, plain_hhi)
from ihtiyat.ihtiyat import compare_plans, evaluate, generate_scenarios, \
    plan_ihtiyat
from ihtiyat.ingest import (attach_shortage_labels, load_ndc_substances,
                            load_shortages)

FRAGILITY_SCALE = 8.0  # snapshot prevalence -> 180-day interruption planning p


def build_formulary(substances, model, seed=5):
    rng = random.Random(seed)
    ranked = sorted(substances, key=model.predict, reverse=True)
    chosen = ranked[:40] + rng.sample(ranked[200:], 40)
    items = []
    for sub in chosen:
        p = min(0.65, max(0.02, FRAGILITY_SCALE * model.predict(sub)))
        demand = round(rng.lognormvariate(math.log(12), 0.9), 2)
        unit_cost = round(rng.lognormvariate(
            math.log(6.0 if sub.injectable else 0.8), 0.8), 2)
        items.append(FormularyItem(
            name=sub.name.title(), demand_per_day=demand,
            unit_cost=unit_cost,
            shelf_life_days=rng.choice([90, 180, 365, 540, 720]),
            current_stock_days=rng.choice([7, 14, 21, 30]),
            fragility=round(p, 4), supplier=sub.top_labeler,
            criticality=rng.choice([1.0, 1.0, 1.5, 2.0, 3.0])))
    return items


def main(data_dir, out_path="docs/evaluation.json"):
    data = Path(data_dir)
    substances = load_ndc_substances(data / "drug-ndc-0001-of-0001.json")
    records, current, unavailable = load_shortages(
        sorted(glob.glob(str(data / "shortages-*.json"))))
    attach_shortage_labels(substances, current, unavailable)
    labels = [1 if s.in_current_shortage else 0 for s in substances]
    labels_unavail = [1 if s.unavailable_or_limited else 0
                      for s in substances]
    model = FragilityModel().fit(substances, labels)
    items = build_formulary(substances, model)
    total_day_cost = sum(it.day_of_cover_cost for it in items)
    budgets = {f"{days}d_uniform_equivalent": round(total_day_cost * days)
               for days in (10, 20, 40)}
    comparisons, ablations, sensitivity = {}, {}, {}
    for label, budget in budgets.items():
        comparisons[label] = compare_plans(items, budget)
    mid_budget = budgets["20d_uniform_equivalent"]
    fresh = generate_scenarios(items, 180, 2000, seed=99)
    for name, kwargs in {
            "full_ihtiyat": {},
            "no_correlation": {"use_correlation": False},
            "no_expiry_waste": {"use_expiry": False},
            "no_fragility_signal": {"use_fragility": False},
            "no_swap": {"swap": False}}.items():
        plan = plan_ihtiyat(items, mid_budget, **kwargs)
        result = evaluate(items, plan.buffer_days, fresh, 180)
        ablations[name] = {
            "interrupted_patient_days": round(result["interrupted"], 1),
            "worst_decile_interrupted":
                round(result["worst_decile_interrupted"], 1),
            "spend": round(plan.spend, 2)}
    for corr in (0.0, 0.3, 0.6, 0.9):
        rows = compare_plans(items, mid_budget)  # planning corr fixed;
        plan = plan_ihtiyat(items, mid_budget, correlation=corr)
        eval_scen = generate_scenarios(items, 180, 2000, seed=99,
                                       correlation=corr)
        result = evaluate(items, plan.buffer_days, eval_scen, 180)
        sensitivity[f"correlation_{corr}"] = round(result["interrupted"], 1)
    for median_outage in (30, 45, 75):
        plan = plan_ihtiyat(items, mid_budget)
        eval_scen = generate_scenarios(
            items, 180, 2000, seed=99, median_outage_days=median_outage)
        result = evaluate(items, plan.buffer_days, eval_scen, 180)
        sensitivity[f"median_outage_{median_outage}d"] = round(
            result["interrupted"], 1)
    no_buffer = evaluate(items, {}, fresh, 180)
    evaluation = {
        "snapshot": "openFDA NDC directory + drug shortages, "
                    "downloaded 2026-12-20 (last_updated 2026-12-18)",
        "substances_scored": len(substances),
        "in_current_shortage_matched": int(sum(labels)),
        "unavailable_or_limited_matched": int(sum(labels_unavail)),
        "shortage_substances_unmatched_note":
            "Shortage listings whose substance name does not match a "
            "single-ingredient finished product are excluded from "
            "scoring; see docs/benchmarks.md.",
        "landscape": landscape(records),
        "fragility_scoring": {
            "plain_hhi_auc": round(auc(
                [plain_hhi(s) for s in substances], labels), 4),
            "sole_source_auc": round(auc(
                [1 if s.n_labelers == 1 else 0 for s in substances],
                labels), 4),
            "injectable_only_auc": round(auc(
                [1 if s.injectable else 0 for s in substances], labels), 4),
            "adapted_index_auc": round(auc(
                [adapted_fragility_index(s) for s in substances],
                labels), 4),
            "logistic_cv_current": cross_validated_auc(substances, labels),
            "logistic_cv_unavailable": cross_validated_auc(
                substances, labels_unavail),
            "coefficients": model.coefficients(),
        },
        "formulary_backtest": {
            "items": len(items),
            "construction": "40 highest-fragility + 40 sampled substances; "
                            "real names/fragility/supplier(top labeler); "
                            "demand/cost/shelf-life/criticality modelled, "
                            "seed 5; fragility planning p = clip(8 x "
                            "snapshot probability, 0.02, 0.65)",
            "median_fragility": round(
                statistics.median(it.fragility for it in items), 4),
            "no_buffer_interrupted_patient_days":
                round(no_buffer["interrupted"], 1),
            "budgets": budgets,
            "comparisons_fresh_scenarios": comparisons,
            "ablations_at_mid_budget": ablations,
            "sensitivity_interrupted_patient_days": sensitivity,
        },
    }
    Path(out_path).write_text(json.dumps(evaluation, indent=2,
                                         ensure_ascii=False))
    print(json.dumps(evaluation["fragility_scoring"], indent=2))
    print(json.dumps(comparisons, indent=2))
    print(json.dumps(ablations, indent=2))
    print("wrote", out_path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2
         else "docs/evaluation.json")
