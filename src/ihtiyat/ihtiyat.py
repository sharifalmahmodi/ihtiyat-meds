"""IHTIYAT -- the original buffer-stock portfolio optimiser.

Problem.  A hospital, pharmacy network or NGO warehouse holds a formulary
of medicines it must keep dispensing.  Supply interruptions arrive
correlated: one manufacturer's plant failure, one importer's licence
freeze or one border closure takes out every line sourced from that
supplier at once.  Buffer stock is the only hedge a facility fully
controls, but the budget is finite, stock expires, and a uniform
"30 days of everything" rule spends most of the money where interruption
is unlikely or cheap.  Existing practice (ABC/VED classification, min-max
levels, uniform days-of-cover) ranks lines one at a time and cannot see
correlation, expiry waste or diminishing returns across the portfolio.

IHTIYAT (Inventory Hedging against Therapeutic Interruption Yielding
Availability Targets), designed from scratch for this constraint
combination, chooses extra buffer days per formulary line to maximise
expected criticality-weighted covered patient-days over a planning
horizon, subject to a cash budget and shelf-life waste, under
supplier-correlated interruption scenarios:

1. Scenario engine: each scenario draws a supplier-level shock (shared
   across that supplier's lines) plus idiosyncratic line shocks, an
   onset day and a lognormal interruption length.  Marginal interruption
   probability per line is calibrated to its fragility score.
2. Objective: covered patient-days = demand x (horizon - interruption
   days beyond stock on hand + buffer), criticality-weighted; buffer
   beyond shelf life is charged expected expiry waste.
3. Search: greedy marginal-gain-per-cost allocation in half-day steps,
   re-evaluating the full correlated objective after every step (so a
   second line from an already-hedged supplier is correctly worth less),
   followed by pairwise swap improvement (move budget from the weakest
   held step to the strongest unheld step while it helps).

Complexity: S scenarios, N lines, K greedy steps.  The objective is
separable per line given the scenario set, so each marginal step gain
is exact from that line's own outage list: O(K*N*H) time where H is the
mean number of scenarios hitting a line, O(N*S) memory worst case.
Scenario count is the accuracy dial and is reported with every plan.
"""
from __future__ import annotations

import math
import random
import statistics

from .domain import BufferPlan, line_keys


def generate_scenarios(items, horizon_days=180, n_scenarios=400, seed=11,
                       correlation=0.6, median_outage_days=45.0,
                       outage_sigma=0.8):
    """Return list of scenarios; each is {item_index: outage_days}.

    ``correlation`` is the share of a line's interruption probability
    driven by its supplier-level shock.  Items without a supplier, or
    with correlation=0, fail independently (the ablation).
    """
    rng = random.Random(seed)
    suppliers = sorted({it.supplier for it in items if it.supplier})
    scenarios = []
    for _ in range(n_scenarios):
        # Nested supplier severity: one shared uniform per supplier;
        # line i is supplier-hit iff U_sup < correlation * p_i. The
        # supplier channel then has probability exactly correlation*p_i
        # for every line (a single all-lines shock at the supplier mean
        # over-hit low-fragility lines and under-hit the most fragile
        # one; see docs/scenario-calibration.json), while the shared U
        # keeps same-supplier hits positively correlated: a severe shock
        # (small U) takes out the fragile lines first, then the rest.
        supplier_u = {sup: rng.random() for sup in suppliers}
        scenario = {}
        for i, it in enumerate(items):
            p = it.fragility
            hit = False
            if it.supplier and supplier_u[it.supplier] < correlation * p:
                hit = True
            else:
                # Idiosyncratic remainder: marginal is exactly p.
                q_sup = correlation * p if it.supplier else 0.0
                p_idio = max(0.0, (p - q_sup) / max(1e-9, 1.0 - q_sup))
                hit = rng.random() < p_idio
            if hit:
                onset = rng.uniform(0, horizon_days * 0.7)
                length = rng.lognormvariate(math.log(median_outage_days),
                                            outage_sigma)
                scenario[i] = max(0.0, min(length, horizon_days - onset))
        scenarios.append(scenario)
    return scenarios


def evaluate(items, buffer_days, scenarios, horizon_days=180):
    """Expected covered / interrupted weighted patient-days."""
    keys = line_keys(items)
    interrupted_per_scenario = []
    total_demand_days = sum(it.demand_per_day * it.criticality
                            for it in items) * horizon_days
    for scenario in scenarios:
        interrupted = 0.0
        for i, outage in scenario.items():
            it = items[i]
            cover = it.current_stock_days + buffer_days.get(keys[i], 0.0)
            interrupted += (it.demand_per_day * it.criticality
                            * max(0.0, outage - cover))
        interrupted_per_scenario.append(interrupted)
    mean_interrupted = (sum(interrupted_per_scenario) / len(scenarios)
                        if scenarios else 0.0)
    ordered = sorted(interrupted_per_scenario)
    worst_decile = (ordered[int(0.9 * (len(ordered) - 1))]
                    if ordered else 0.0)
    return {
        "covered": total_demand_days - mean_interrupted,
        "interrupted": mean_interrupted,
        "worst_decile_interrupted": worst_decile,
        "total_demand_days": total_demand_days,
    }


def _step_cost(item, extra_days, waste_rate=0.5):
    """Cash cost of buffer, plus expected expiry waste beyond shelf life."""
    cost = item.day_of_cover_cost * extra_days
    over = max(0.0, item.current_stock_days + extra_days
               - item.shelf_life_days)
    return cost + waste_rate * item.day_of_cover_cost * over


def _outages_by_item(items, scenarios):
    """Per-item outage-day lists; the objective is separable per item
    given scenarios (correlation lives in scenario generation), so a
    marginal buffer step for one line never needs a full re-evaluation.
    """
    outages = [[] for _ in items]
    for scenario in scenarios:
        for i, days in scenario.items():
            outages[i].append(days)
    return outages


def _step_gain(item, outages_i, buffer_days, step_days, n_scenarios):
    cover = item.current_stock_days + buffer_days
    saved = sum(min(step_days, max(0.0, days - cover)) for days in outages_i)
    return item.demand_per_day * item.criticality * saved / n_scenarios


def plan_ihtiyat(items, budget, horizon_days=180, n_scenarios=400,
                 seed=11, correlation=0.6, use_expiry=True,
                 use_correlation=True, use_fragility=True, swap=True,
                 step_days=2.0):
    """Greedy marginal-gain allocation + swap improvement.

    Marginal gains are exact per line under the scenario set (see
    _outages_by_item), so each greedy step costs O(N*S) worst case and
    far less in practice: only lines hit in some scenario can gain.

    Zero-cost lines (donated / free stock, ``unit_cost == 0``) are
    allocated by gain at an infinite gain-per-cost ratio, capped by the
    same horizon rule and gain > 0 stopping rule as paid steps; before
    0.4.0 the greedy loop skipped ``cost <= 0`` steps entirely, so free
    lines got buffer only by robbing a paid donor in the swap phase
    (docs/free-cost.json).
    """
    from numbers import Real

    def _finite_param(field_name, value):
        if isinstance(value, bool) or not isinstance(value, Real) \
                or not math.isfinite(value):
            raise ValueError(f"{field_name} must be a finite number, "
                             f"got {value!r}")
        return value

    if _finite_param("budget", budget) < 0:
        raise ValueError("budget must be >= 0")
    if _finite_param("horizon_days", horizon_days) <= 0:
        raise ValueError("horizon_days must be > 0")
    if isinstance(n_scenarios, bool) \
            or not isinstance(n_scenarios, int) or n_scenarios < 1:
        raise ValueError("n_scenarios must be an integer >= 1, "
                         f"got {n_scenarios!r}")
    if not 0.0 <= _finite_param("correlation", correlation) <= 1.0:
        raise ValueError("correlation must be in [0, 1]")
    if _finite_param("step_days", step_days) <= 0:
        raise ValueError("step_days must be > 0")
    for it in items:
        it.validate()
    effective = []
    for it in items:
        clone = type(it)(**{**it.__dict__})
        if not use_fragility:
            clone.fragility = (sum(x.fragility for x in items)
                               / len(items))
        effective.append(clone)
    scenarios = generate_scenarios(
        effective, horizon_days, n_scenarios, seed,
        correlation=correlation if use_correlation else 0.0)
    outages = _outages_by_item(effective, scenarios)
    keys = line_keys(items)
    buffer = {k: 0.0 for k in keys}
    spend = 0.0

    def added_cost(i, it, extra):
        if use_expiry:
            return (_step_cost(it, buffer[keys[i]] + extra)
                    - _step_cost(it, buffer[keys[i]]))
        return it.day_of_cover_cost * extra

    while True:
        best = None
        for i, it in enumerate(effective):
            if buffer[keys[i]] + step_days > horizon_days:
                continue
            cost = added_cost(i, it, step_days)
            if spend + cost > budget:
                continue
            gain = _step_gain(it, outages[i], buffer[keys[i]], step_days,
                              n_scenarios)
            if gain <= 0:
                continue
            # A zero-cost step (free/donated line) has infinite
            # gain-per-cost and is taken by gain among free steps;
            # paid-step ordering and tie-breaking are unchanged, so
            # formularies without free lines plan identically to 0.3.0.
            ratio = gain / cost if cost > 0 else math.inf
            if best is None or ratio > best[0] or (
                    ratio == math.inf and best[0] == math.inf
                    and gain > best[3]):
                best = (ratio, i, cost, gain)
        if best is None:
            break
        _, i, cost, _gain = best
        buffer[keys[i]] += step_days
        spend += cost
    if swap:
        # Move one step from the line that loses least to the line that
        # gains most, while the move pays and stays in budget.
        for _ in range(200):
            donors = []
            for i, it in enumerate(effective):
                if buffer[keys[i]] >= step_days:
                    loss = _step_gain(it, outages[i],
                                      buffer[keys[i]] - step_days,
                                      step_days, n_scenarios)
                    freed = (_step_cost(it, buffer[keys[i]])
                             - _step_cost(it, buffer[keys[i]] - step_days)) \
                        if use_expiry else it.day_of_cover_cost * step_days
                    donors.append((loss, i, freed))
            receivers = []
            for i, it in enumerate(effective):
                if buffer[keys[i]] + step_days <= horizon_days:
                    gain = _step_gain(it, outages[i], buffer[keys[i]],
                                      step_days, n_scenarios)
                    cost = added_cost(i, it, step_days)
                    receivers.append((gain, i, cost))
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
    result = evaluate(effective, buffer, scenarios, horizon_days)
    return BufferPlan(buffer_days=buffer, spend=spend, budget=budget,
                      expected_covered_patient_days=result["covered"],
                      expected_interrupted_patient_days=result["interrupted"],
                      worst_decile_interrupted=
                      result["worst_decile_interrupted"],
                      method="ihtiyat")


def plan_uniform(items, budget, horizon_days=180, n_scenarios=400, seed=11):
    """Baseline: same extra days of cover on every line."""
    total_day_cost = sum(it.day_of_cover_cost for it in items)
    days = budget / total_day_cost if total_day_cost else 0.0
    buffer = {k: days for k in line_keys(items)}
    scenarios = generate_scenarios(items, horizon_days, n_scenarios, seed)
    result = evaluate(items, buffer, scenarios, horizon_days)
    return BufferPlan(buffer_days=buffer, spend=budget, budget=budget,
                      expected_covered_patient_days=result["covered"],
                      expected_interrupted_patient_days=result["interrupted"],
                      worst_decile_interrupted=
                      result["worst_decile_interrupted"],
                      method="uniform-days")


def plan_ranked(items, budget, key, method, horizon_days=180,
                n_scenarios=400, seed=11, cap_days=90.0):
    """Baseline: fill lines in ranked order up to a cap (ABC/VED style)."""
    keys = line_keys(items)
    key_of = {id(it): k for it, k in zip(items, keys)}
    buffer = {k: 0.0 for k in keys}
    spend = 0.0
    for it in sorted(items, key=key, reverse=True):
        room = max(0.0, cap_days - it.current_stock_days)
        affordable = (budget - spend) / it.day_of_cover_cost \
            if it.day_of_cover_cost else room
        take = min(room, affordable)
        if take <= 0:
            continue
        buffer[key_of[id(it)]] = take
        spend += take * it.day_of_cover_cost
        if spend >= budget:
            break
    scenarios = generate_scenarios(items, horizon_days, n_scenarios, seed)
    result = evaluate(items, buffer, scenarios, horizon_days)
    return BufferPlan(buffer_days=buffer, spend=spend, budget=budget,
                      expected_covered_patient_days=result["covered"],
                      expected_interrupted_patient_days=result["interrupted"],
                      worst_decile_interrupted=
                      result["worst_decile_interrupted"],
                      method=method)


def compare_plans(items, budget, horizon_days=180, n_scenarios=400,
                  seed=11, eval_seed=99, eval_scenarios=2000):
    """All methods planned on one scenario set, judged on a fresh set.

    Planning and evaluation seeds differ so a method cannot win by
    overfitting its own scenarios.
    """
    plans = [
        plan_ihtiyat(items, budget, horizon_days, n_scenarios, seed),
        plan_uniform(items, budget, horizon_days, n_scenarios, seed),
        plan_ranked(items, budget, key=lambda it: it.fragility,
                    method="fragility-rank", horizon_days=horizon_days,
                    n_scenarios=n_scenarios, seed=seed),
        plan_ranked(items, budget,
                    key=lambda it: it.demand_per_day * it.unit_cost,
                    method="spend-rank (ABC)", horizon_days=horizon_days,
                    n_scenarios=n_scenarios, seed=seed),
        plan_ranked(items, budget,
                    key=lambda it: it.fragility * it.demand_per_day
                    * it.criticality / max(1e-9, it.day_of_cover_cost),
                    method="risk-per-cost-rank", horizon_days=horizon_days,
                    n_scenarios=n_scenarios, seed=seed),
    ]
    fresh = generate_scenarios(items, horizon_days, eval_scenarios, eval_seed)
    rows = []
    for plan in plans:
        result = evaluate(items, plan.buffer_days, fresh, horizon_days)
        rows.append({
            "method": plan.method, "spend": round(plan.spend, 2),
            "covered_patient_days": round(result["covered"], 1),
            "interrupted_patient_days": round(result["interrupted"], 1),
            "worst_decile_interrupted":
                round(result["worst_decile_interrupted"], 1),
            "lines_buffered": sum(1 for v in plan.buffer_days.values()
                                  if v > 0),
        })
    return rows
