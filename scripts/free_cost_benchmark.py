"""Free-cost line audit (0.4.0): donated stock and input validation.

Legacy behaviour is REPRODUCED in this script, not measured on a
0.3.0 install: ``plan_legacy`` re-implements the 0.3.0 greedy loop
faithfully (it skipped every step with ``cost <= 0``, so a free /
donated line with ``unit_cost == 0`` could receive buffer only by
robbing a paid donor in the swap phase, stranding the freed budget)
plus the unchanged swap phase, and ``legacy_validate`` re-implements
the 0.3.0 field checks exactly (``current_stock_days`` unchecked, NaN
passing bare comparisons, bool/string types passing or crashing
inconsistently).  Scenario generation, step cost/gain and evaluation
helpers are shared with current code -- they did not change in 0.4.0.
The fixed arm is the shipped ``plan_ihtiyat`` / ``validate``.

Design and bars were preregistered before measuring (run notes,
2026-12-25; no spot probe preceded them): the example formulary with
every 3rd line in CSV order (indices 0, 3, 6, 9, 12, 15; 6 of 16)
set to ``unit_cost = 0``, budget 20,000, horizon 180, 400 planning
scenarios seed 11, judged also on fresh seed-99 scenarios; a clean
control on the unmodified formulary; and a one-field invalid-input
grid.  Writes docs/free-cost.json.
"""
import json
import math
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ihtiyat.domain import FormularyItem, line_keys
from ihtiyat.ihtiyat import (_outages_by_item, _step_cost, _step_gain,
                             evaluate, generate_scenarios, plan_ihtiyat)
from ihtiyat.ingest import load_formulary_csv

ROOT = Path(__file__).resolve().parents[1]
BUDGET, HORIZON, N_SCEN, SEED, STEP = 20000, 180, 400, 11, 2.0


def legacy_validate(it):
    """The 0.3.0 FormularyItem.validate checks, reproduced exactly."""
    if not it.name or not it.name.strip():
        raise ValueError("formulary line name must be non-empty")
    if it.line_id and not it.line_id.strip():
        raise ValueError(f"{it.name}: line_id must be non-empty")
    if it.demand_per_day <= 0:
        raise ValueError(f"{it.name}: demand_per_day must be > 0")
    if it.unit_cost < 0:
        raise ValueError(f"{it.name}: unit_cost must be >= 0")
    if it.shelf_life_days <= 0:
        raise ValueError(f"{it.name}: shelf_life_days must be > 0")
    if not 0.0 <= it.fragility <= 1.0:
        raise ValueError(f"{it.name}: fragility must be in [0, 1]")
    if it.criticality <= 0:
        raise ValueError(f"{it.name}: criticality must be > 0")


def plan_legacy(items, budget=BUDGET, horizon_days=HORIZON,
                n_scenarios=N_SCEN, seed=SEED, correlation=0.6,
                step_days=STEP):
    """0.3.0 plan_ihtiyat greedy + swap, reproduced faithfully.

    The one legacy defect under audit is the greedy skip
    ``cost <= 0``; everything else mirrors the shipped code.
    Returns (buffer_days dict, spend).
    """
    for it in items:
        legacy_validate(it)
    scenarios = generate_scenarios(items, horizon_days, n_scenarios,
                                   seed, correlation=correlation)
    outages = _outages_by_item(items, scenarios)
    keys = line_keys(items)
    buffer = {k: 0.0 for k in keys}
    spend = 0.0

    def added_cost(i, it, extra):
        return (_step_cost(it, buffer[keys[i]] + extra)
                - _step_cost(it, buffer[keys[i]]))

    while True:
        best = None
        for i, it in enumerate(items):
            if buffer[keys[i]] + step_days > horizon_days:
                continue
            cost = added_cost(i, it, step_days)
            if spend + cost > budget or cost <= 0:  # legacy skip
                continue
            gain = _step_gain(it, outages[i], buffer[keys[i]],
                              step_days, n_scenarios)
            if gain > 0 and (best is None or gain / cost > best[0]):
                best = (gain / cost, i, cost)
        if best is None:
            break
        _, i, cost = best
        buffer[keys[i]] += step_days
        spend += cost
    for _ in range(200):  # swap phase, unchanged in 0.4.0
        donors = []
        for i, it in enumerate(items):
            if buffer[keys[i]] >= step_days:
                loss = _step_gain(it, outages[i],
                                  buffer[keys[i]] - step_days,
                                  step_days, n_scenarios)
                freed = (_step_cost(it, buffer[keys[i]])
                         - _step_cost(it, buffer[keys[i]] - step_days))
                donors.append((loss, i, freed))
        receivers = []
        for i, it in enumerate(items):
            if buffer[keys[i]] + step_days <= horizon_days:
                gain = _step_gain(it, outages[i], buffer[keys[i]],
                                  step_days, n_scenarios)
                receivers.append((gain, i, added_cost(i, it, step_days)))
        best_move = None
        for loss, donor, freed in donors:
            for gain, receiver, cost in receivers:
                if donor == receiver:
                    continue
                if spend - freed + cost > budget:
                    continue
                net = gain - loss
                if net > 1e-9 and (best_move is None
                                   or net > best_move[0]):
                    best_move = (net, donor, receiver, freed, cost)
        if best_move is None:
            break
        _, donor, receiver, freed, cost = best_move
        buffer[keys[donor]] -= step_days
        buffer[keys[receiver]] += step_days
        spend += cost - freed
    return buffer, spend


def variant_items():
    items = load_formulary_csv(ROOT / "examples" / "formulary_example.csv")
    free_idx = [i for i in range(len(items)) if i % 3 == 0]
    for i in free_idx:
        items[i].unit_cost = 0.0  # donated / free stock line
    return items, free_idx


def invalid_grid():
    nan, inf = float("nan"), float("inf")
    base = dict(name="Base", demand_per_day=10, unit_cost=1,
                shelf_life_days=365, current_stock_days=14,
                fragility=0.2, supplier="S", criticality=1.0,
                line_id="")
    cases = []
    for field, values in [
            ("name", ["", "   ", 123, None]),
            ("line_id", [123, None, "   "]),
            ("supplier", [123, None]),
            ("demand_per_day", [0, -1, nan, inf, -inf, True, "10", None]),
            ("unit_cost", [-1, nan, inf, -inf, True, "1", None]),
            ("shelf_life_days", [0, -5, nan, inf, True, "365", None]),
            ("current_stock_days", [-1, nan, inf, -inf, True, "14", None]),
            ("fragility", [-0.1, 1.1, nan, inf, True, "0.2", None]),
            ("criticality", [0, -1, nan, inf, True, "1", None])]:
        for value in values:
            cases.append((field, value))
    rows = []
    for field, value in cases:
        item = FormularyItem(**{**base, field: value})
        try:
            legacy_validate(item)
            legacy = "silent_accept"
        except ValueError:
            legacy = "value_error"
        except Exception as exc:  # inconsistent crash type
            legacy = f"other_exception:{type(exc).__name__}"
        try:
            item.validate()
            fixed = "silent_accept"
        except ValueError as exc:
            fixed = ("named_value_error" if field in str(exc)
                     else f"unnamed_value_error:{exc}")
        except Exception as exc:
            fixed = f"other_exception:{type(exc).__name__}"
        rows.append({"field": field, "value": repr(value),
                     "legacy": legacy, "fixed": fixed})
    return rows


def plan_param_grid(items):
    nan, inf = float("nan"), float("inf")
    cases = [("budget", -1), ("budget", nan), ("budget", inf),
             ("budget", True), ("budget", "20000"),
             ("horizon_days", 0), ("horizon_days", -1),
             ("horizon_days", nan),
             ("n_scenarios", 0), ("n_scenarios", -1),
             ("n_scenarios", 2.5), ("n_scenarios", True),
             ("n_scenarios", "400"),
             ("correlation", -0.1), ("correlation", 1.1),
             ("correlation", nan),
             ("step_days", 0), ("step_days", -2), ("step_days", nan),
             ("step_days", inf)]
    rows = []
    for field, value in cases:
        kwargs = {"budget": BUDGET, "n_scenarios": 10, field: value}
        try:
            plan_ihtiyat(items, **kwargs)
            outcome = "silent_accept"
        except ValueError as exc:
            outcome = ("named_value_error" if field in str(exc)
                       else f"unnamed_value_error:{exc}")
        except Exception as exc:
            outcome = f"other_exception:{type(exc).__name__}"
        rows.append({"field": field, "value": repr(value),
                     "fixed": outcome})
    return rows


def main():
    items, free_idx = variant_items()
    keys = line_keys(items)
    free_keys = [keys[i] for i in free_idx]

    legacy_buffer, legacy_spend = plan_legacy(items)
    fixed = plan_ihtiyat(items, budget=BUDGET, horizon_days=HORIZON,
                         n_scenarios=N_SCEN, seed=SEED)
    planning = generate_scenarios(items, HORIZON, N_SCEN, SEED)
    fresh = generate_scenarios(items, HORIZON, 2000, 99)

    def judged(buffer, scenarios):
        return round(evaluate(items, buffer, scenarios,
                              HORIZON)["interrupted"], 1)

    outages = _outages_by_item(items, planning)
    free_detail = {}
    for i in free_idx:
        nxt = _step_gain(items[i], outages[i], fixed.buffer_days[keys[i]],
                         STEP, N_SCEN)
        free_detail[keys[i]] = {
            "legacy_buffer_days": legacy_buffer[keys[i]],
            "fixed_buffer_days": fixed.buffer_days[keys[i]],
            "fixed_next_step_gain": round(nxt, 4),
        }
    fixed_true_cost = sum(_step_cost(it, fixed.buffer_days[k])
                          for it, k in zip(items, keys))

    clean = load_formulary_csv(ROOT / "examples" / "formulary_example.csv")
    clean_legacy_buffer, clean_legacy_spend = plan_legacy(clean)
    clean_fixed = plan_ihtiyat(clean, budget=BUDGET, horizon_days=HORIZON,
                               n_scenarios=N_SCEN, seed=SEED)

    grid = invalid_grid()
    param_grid = plan_param_grid(clean)

    result = {
        "design": {
            "formulary": "examples/formulary_example.csv, every 3rd "
                         "line in CSV order (indices 0,3,6,9,12,15; "
                         "6 of 16) set unit_cost=0 (donated stock)",
            "free_lines": free_keys,
            "budget": BUDGET, "horizon_days": HORIZON,
            "planning_scenarios": N_SCEN, "planning_seed": SEED,
            "fresh_scenarios": 2000, "fresh_seed": 99,
            "legacy_arm": "faithful in-script reproduction of the "
                          "0.3.0 greedy (skip cost<=0) + swap and of "
                          "0.3.0 validate(); not a 0.3.0 install",
        },
        "legacy_reproduction": {
            "spend": round(legacy_spend, 2),
            "unspent_budget": round(BUDGET - legacy_spend, 2),
            "free_line_buffer_days_total":
                sum(legacy_buffer[k] for k in free_keys),
            "interrupted_planning_scenarios":
                judged(legacy_buffer, planning),
            "interrupted_fresh_scenarios": judged(legacy_buffer, fresh),
            "buffer_days": {k: legacy_buffer[k] for k in keys},
        },
        "fixed_0_4_0": {
            "spend": round(fixed.spend, 2),
            "unspent_budget": round(BUDGET - fixed.spend, 2),
            "spend_accounting_gap": round(
                abs(fixed_true_cost - fixed.spend), 6),
            "free_line_buffer_days_total":
                sum(fixed.buffer_days[k] for k in free_keys),
            "interrupted_planning_scenarios":
                judged(fixed.buffer_days, planning),
            "interrupted_fresh_scenarios":
                judged(fixed.buffer_days, fresh),
            "buffer_days": {k: fixed.buffer_days[k] for k in keys},
            "free_line_detail": free_detail,
        },
        "clean_control_no_free_lines": {
            "buffer_identical":
                clean_legacy_buffer == clean_fixed.buffer_days,
            "spend_identical": clean_legacy_spend == clean_fixed.spend,
            "spend": round(clean_fixed.spend, 2),
        },
        "invalid_input_grid": {
            "cases": len(grid),
            "legacy_silent_accept":
                sum(1 for r in grid if r["legacy"] == "silent_accept"),
            "legacy_value_error":
                sum(1 for r in grid if r["legacy"] == "value_error"),
            "legacy_other_exception":
                sum(1 for r in grid
                    if r["legacy"].startswith("other_exception")),
            "fixed_named_value_error":
                sum(1 for r in grid if r["fixed"] == "named_value_error"),
            "fixed_silent_accept":
                sum(1 for r in grid if r["fixed"] == "silent_accept"),
            "rows": grid,
        },
        "plan_parameter_grid_fixed_only": {
            "cases": len(param_grid),
            "fixed_named_value_error":
                sum(1 for r in param_grid
                    if r["fixed"] == "named_value_error"),
            "rows": param_grid,
            "note": "legacy had no plan-parameter validation (by "
                    "inspection); legacy values not executed, some "
                    "would not terminate (step_days=0)",
        },
    }
    leg, fix = result["legacy_reproduction"], result["fixed_0_4_0"]
    result["bars"] = {
        "B1_fixed_free_buffer_gt_legacy":
            fix["free_line_buffer_days_total"]
            > leg["free_line_buffer_days_total"],
        "B2_fixed_interrupted_lt_legacy_planning_and_fresh":
            fix["interrupted_planning_scenarios"]
            < leg["interrupted_planning_scenarios"]
            and fix["interrupted_fresh_scenarios"]
            < leg["interrupted_fresh_scenarios"],
        "B3_fixed_spend_within_budget_and_exact":
            fix["spend"] <= BUDGET and fix["spend_accounting_gap"] < 0.01,
        "B4_no_free_line_at_zero_with_positive_gain": all(
            d["fixed_buffer_days"] > 0 or d["fixed_next_step_gain"] <= 0
            for d in free_detail.values()),
        "B5_grid_legacy_silent_gt0_and_fixed_refuses_all_named":
            result["invalid_input_grid"]["legacy_silent_accept"] > 0
            and result["invalid_input_grid"]["fixed_named_value_error"]
            == len(grid),
        "B6_clean_control_identical":
            result["clean_control_no_free_lines"]["buffer_identical"]
            and result["clean_control_no_free_lines"]["spend_identical"],
        "B7_headline_metrics_unchanged":
            "stated: fix touches only zero-cost steps and validation; "
            "AUC/backtest numbers not re-run or altered",
    }
    print(json.dumps(result, indent=2))
    out = ROOT / "docs" / "free-cost.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
