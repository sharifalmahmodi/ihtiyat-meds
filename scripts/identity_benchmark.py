"""Line-identity audit (0.3.0): duplicate-name formulary lines.

Legacy figures were measured on 0.2.0 before the fix (2026-12-24,
pre-registered in the run notes): on the formulary below the plan
reported spend 19,999.8 with buffer {Insulin Glargine: 92, Metformin:
112, Heparin: 76} days, while applying those days to every line
sharing the name truly costs 36,086.8 (1.80x).  This script re-runs
the same formulary on current code and verifies per-line accounting,
and (with an NDC snapshot argument) grounds how common same-name
multi-form lines are in the real openFDA directory.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ihtiyat.domain import FormularyItem, line_keys
from ihtiyat.ihtiyat import _step_cost, plan_ihtiyat

LEGACY_0_2_0 = {"reported_spend": 19999.8, "true_cost_all_lines": 36086.8,
                "ratio": 1.804,
                "buffer_days_collapsed": {"Insulin Glargine": 92.0,
                                          "Metformin": 112.0,
                                          "Heparin": 76.0}}


def formulary():
    return [
        FormularyItem("Insulin Glargine", 55, 2.90, 365, 21, 0.30, "E", 3),
        FormularyItem("Insulin Glargine", 20, 5.10, 365, 7, 0.42, "E2", 3),
        FormularyItem("Insulin Glargine", 10, 1.20, 180, 30, 0.18, "F", 2),
        FormularyItem("Metformin", 120, 0.08, 720, 30, 0.08, "F", 1.5),
        FormularyItem("Heparin", 18, 4.20, 540, 14, 0.42, "A", 3),
        FormularyItem("Heparin", 6, 9.00, 365, 10, 0.38, "B", 3),
    ]


def main():
    items = formulary()
    plan = plan_ihtiyat(items, budget=20000, n_scenarios=400)
    keys = line_keys(items)
    true_cost = sum(_step_cost(it, plan.buffer_days[k])
                    for it, k in zip(items, keys))
    result = {
        "legacy_0_2_0_measured_before_fix": LEGACY_0_2_0,
        "current": {
            "line_keys": keys,
            "buffer_days": {k: plan.buffer_days[k] for k in keys},
            "reported_spend": round(plan.spend, 2),
            "true_cost_all_lines": round(true_cost, 2),
            "spend_matches_per_line_cost": abs(true_cost - plan.spend) < 1.0,
            "expected_interrupted_patient_days":
                round(plan.expected_interrupted_patient_days, 1),
        },
    }
    if len(sys.argv) > 1:
        from ihtiyat.ingest import load_ndc_substances
        subs = load_ndc_substances(sys.argv[1])
        multi = [s for s in subs if s.n_forms >= 2]
        result["openfda_ndc_grounding"] = {
            "substances": len(subs),
            "multi_dosage_form": len(multi),
            "multi_dosage_form_share": round(len(multi) / len(subs), 3),
            "max_forms_one_substance": max(s.n_forms for s in subs),
        }
    print(json.dumps(result, indent=2))
    out = Path(__file__).resolve().parents[1] / "docs" / "line-identity.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
