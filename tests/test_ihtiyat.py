import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ihtiyat.analytics import landscape
from ihtiyat.domain import FormularyItem, Substance
from ihtiyat.fragility import (FragilityModel, adapted_fragility_index, auc,
                               cross_validated_auc, plain_hhi)
from ihtiyat.ihtiyat import (compare_plans, evaluate, generate_scenarios,
                             plan_ihtiyat, plan_uniform)
from ihtiyat.ingest import load_formulary_csv
from ihtiyat.report import arabic_plan_sheet
from ihtiyat.store import Store
from ihtiyat.worker import process_one


def substance(name="X", injectable=False, hhi=0.5, n_labelers=2,
              n_products=10, rx=0.5):
    return Substance(name=name, n_labelers=n_labelers, n_products=n_products,
                     hhi=hhi, injectable=injectable, rx_share=rx,
                     anda_share=0.5, n_forms=2, n_routes=1,
                     median_marketing_year=2015.0)


def items(n=12):
    return [FormularyItem(name=f"Med {i}", demand_per_day=5 + i,
                          unit_cost=0.5 + 0.3 * i, shelf_life_days=365,
                          current_stock_days=14,
                          fragility=0.05 + 0.04 * (i % 5),
                          supplier=f"S{i % 3}", criticality=1.0)
            for i in range(n)]


def test_auc_perfect_and_reversed():
    assert auc([0.1, 0.2, 0.9], [0, 0, 1]) == 1.0
    assert auc([0.9, 0.2, 0.1], [0, 0, 1]) == 0.0
    assert auc([0.5, 0.5], [0, 1]) == 0.5


def test_effective_suppliers():
    assert substance(hhi=0.25).effective_suppliers == 4.0


def test_adapted_index_rewards_injectable_over_concentration():
    sterile_many = substance(injectable=True, hhi=0.1, n_products=100,
                             rx=1.0)
    oral_sole = substance(injectable=False, hhi=1.0, n_products=2, rx=0.0)
    assert plain_hhi(oral_sole) > plain_hhi(sterile_many)
    assert adapted_fragility_index(sterile_many) > \
        adapted_fragility_index(oral_sole)


def test_logistic_learns_injectable_signal():
    subs, labels = [], []
    for i in range(120):
        inj = i % 2 == 0
        subs.append(substance(name=f"S{i}", injectable=inj,
                              hhi=0.2 + (i % 7) * 0.05,
                              n_products=5 + i % 40, rx=0.9 if inj else 0.2))
        labels.append(1 if inj and i % 4 == 0 else 0)
    result = cross_validated_auc(subs, labels)
    assert result["auc"] > 0.75
    model = FragilityModel().fit(subs, labels)
    assert model.predict(subs[0]) > model.predict(subs[1])
    assert FragilityModel.from_dict(model.to_dict()).predict(subs[0]) == \
        model.predict(subs[0])


def test_scenarios_deterministic_and_marginal():
    its = items(20)
    a = generate_scenarios(its, 180, 50, seed=3)
    b = generate_scenarios(its, 180, 50, seed=3)
    assert a == b
    # Marginal calibration is exact for a homogeneous supplier group;
    # in mixed groups the shared shock lifts low-fragility lines toward
    # the supplier mean (documented behaviour, docs/algorithms.md).
    homo = [FormularyItem(name=f"H{i}", demand_per_day=10, unit_cost=1,
                          shelf_life_days=365, fragility=0.2,
                          supplier="S") for i in range(5)]
    many = generate_scenarios(homo, 180, 4000, seed=3)
    hit_rate = sum(1 for sc in many if 0 in sc) / len(many)
    assert abs(hit_rate - 0.2) < 0.03


def test_correlation_clusters_outages():
    its = [FormularyItem(name=f"M{i}", demand_per_day=10, unit_cost=1,
                         shelf_life_days=365, fragility=0.3, supplier="S")
           for i in range(6)]
    corr = generate_scenarios(its, 180, 1000, seed=1, correlation=0.9)
    indep = generate_scenarios(its, 180, 1000, seed=1, correlation=0.0)
    joint_corr = sum(1 for sc in corr if len(sc) >= 4) / len(corr)
    joint_indep = sum(1 for sc in indep if len(sc) >= 4) / len(indep)
    assert joint_corr > joint_indep


def test_plan_respects_budget_and_helps():
    its = items()
    plan = plan_ihtiyat(its, budget=3000, n_scenarios=200)
    assert plan.spend <= 3000 + 1e-6
    fresh = generate_scenarios(its, 180, 1000, seed=42)
    assert evaluate(its, plan.buffer_days, fresh)["interrupted"] < \
        evaluate(its, {}, fresh)["interrupted"]


def test_plan_beats_uniform_on_fresh_scenarios():
    its = items(16)
    rows = compare_plans(its, budget=4000, n_scenarios=300,
                         eval_scenarios=1500)
    by_method = {r["method"]: r for r in rows}
    assert by_method["ihtiyat"]["interrupted_patient_days"] <= \
        by_method["uniform-days"]["interrupted_patient_days"]


def test_zero_budget_buys_nothing():
    plan = plan_ihtiyat(items(), budget=0, n_scenarios=50)
    assert plan.spend == 0
    assert all(v == 0 for v in plan.buffer_days.values())


def test_expiry_waste_discourages_overstocking_short_life():
    short = FormularyItem(name="Short", demand_per_day=10, unit_cost=1,
                          shelf_life_days=20, current_stock_days=14,
                          fragility=0.5, supplier="A")
    long = FormularyItem(name="Long", demand_per_day=10, unit_cost=1,
                         shelf_life_days=720, current_stock_days=14,
                         fragility=0.5, supplier="B")
    plan = plan_ihtiyat([short, long], budget=2000, n_scenarios=300)
    assert plan.buffer_days["Long"] >= plan.buffer_days["Short"]


def test_invalid_item_rejected():
    bad = FormularyItem(name="Bad", demand_per_day=0, unit_cost=1,
                        shelf_life_days=90)
    try:
        plan_ihtiyat([bad], budget=100, n_scenarios=10)
        raise AssertionError("should have raised")
    except ValueError:
        pass


def test_uniform_baseline_spends_budget():
    plan = plan_uniform(items(), budget=1000, n_scenarios=50)
    assert abs(plan.spend - 1000) < 1e-6
    assert len(set(plan.buffer_days.values())) == 1


def test_landscape_counts():
    records = [
        {"status": "Current", "availability": "Unavailable",
         "dosage_form": "Injection", "therapeutic_category": ["Oncology"],
         "initial_posting_date": "01/01/2025",
         "shortage_reason": "Demand increase for the drug"},
        {"status": "Current", "availability": "Available",
         "dosage_form": "Tablet", "therapeutic_category": ["Oncology"],
         "initial_posting_date": "06/01/2026"},
        {"status": "To Be Discontinued", "availability": None,
         "dosage_form": "Tablet", "therapeutic_category": [],
         "initial_posting_date": "01/01/2024"},
    ]
    result = landscape(records)
    assert result["current_listings"] == 2
    assert result["unavailable_or_limited_share"] == 0.5
    assert result["to_be_discontinued"] == 1


def test_store_and_worker_roundtrip():
    store = Store(":memory:")
    sid = store.add_snapshot("test", [substance(name="A"),
                                      substance(name="B")])
    assert store.list_snapshots()[0]["id"] == sid
    assert len(store.substances()) == 2
    job_id = store.enqueue("plan", {
        "items": [it.__dict__ for it in items(6)], "budget": 1000})
    result = process_one(store, job_id)
    assert result["method"] == "ihtiyat"
    assert store.job(job_id)["status"] == "done"


def test_arabic_sheet_renders():
    its = items(6)
    plan = plan_ihtiyat(its, budget=2000, n_scenarios=100)
    sheet = arabic_plan_sheet(plan, its, "مستشفى تجريبي")
    assert "خطة احتياطي الأدوية" in sheet
    assert "لا تصف علاجًا" in sheet


def test_example_formulary_loads():
    path = Path(__file__).resolve().parents[1] / "examples" / \
        "formulary_example.csv"
    loaded = load_formulary_csv(path)
    assert len(loaded) >= 10
    assert all(it.supplier for it in loaded)


def test_scenario_marginal_equals_fragility_heterogeneous_supplier():
    # Regression (0.2.0): one all-lines supplier shock at the supplier
    # mean over-hit low-fragility lines (p=0.05 marginal was 0.182) and
    # under-hit fragile ones. Nested severity keeps marginal == p.
    its = [FormularyItem(name=f"s{i}", demand_per_day=1, unit_cost=1,
                         shelf_life_days=365, current_stock_days=0,
                         fragility=p, supplier="X", criticality=1)
           for i, p in enumerate([0.05, 0.5, 0.05, 0.5])]
    scenarios = generate_scenarios(its, n_scenarios=60000, seed=7)
    for i, it in enumerate(its):
        rate = sum(1 for s in scenarios if i in s) / len(scenarios)
        assert abs(rate - it.fragility) < 0.01, (it.name, rate)


def test_scenario_same_supplier_hits_stay_correlated():
    its = [FormularyItem(name=f"s{i}", demand_per_day=1, unit_cost=1,
                         shelf_life_days=365, current_stock_days=0,
                         fragility=0.3, supplier="X", criticality=1)
           for i in range(2)]
    scenarios = generate_scenarios(its, n_scenarios=60000, seed=7)
    joint = sum(1 for s in scenarios if 0 in s and 1 in s) / len(scenarios)
    assert joint > 0.3 * 0.3 * 1.5  # well above independent product


def test_duplicate_names_are_distinct_lines():
    # Regression (0.3.0): same generic in several strengths/forms
    # collapsed into one buffer entry; spend was charged once while
    # evaluate() applied the days to every same-name line.
    from ihtiyat.domain import line_keys
    from ihtiyat.ihtiyat import _step_cost
    its = [
        FormularyItem("Insulin", 55, 2.90, 365, 21, 0.30, "E", 3),
        FormularyItem("Insulin", 20, 5.10, 365, 7, 0.42, "E2", 3),
        FormularyItem("Insulin", 10, 1.20, 180, 30, 0.18, "F", 2),
        FormularyItem("Metformin", 120, 0.08, 720, 30, 0.08, "F", 1.5),
    ]
    assert line_keys(its) == ["Insulin", "Insulin [2]", "Insulin [3]",
                              "Metformin"]
    plan = plan_ihtiyat(its, budget=20000, n_scenarios=400)
    assert set(plan.buffer_days) == set(line_keys(its))
    true_cost = sum(_step_cost(it, plan.buffer_days[k])
                    for it, k in zip(its, line_keys(its)))
    assert abs(true_cost - plan.spend) < 1.0
    sheet = arabic_plan_sheet(plan, its)
    assert "Insulin [2]" in sheet


def test_explicit_line_id_honoured_and_duplicates_refused():
    from ihtiyat.domain import line_keys
    its = [FormularyItem("Insulin", 10, 1, 365, line_id="INS-PEN"),
           FormularyItem("Insulin", 10, 1, 365, line_id="INS-VIAL")]
    assert line_keys(its) == ["INS-PEN", "INS-VIAL"]
    dup = [FormularyItem("A", 10, 1, 365, line_id="X"),
           FormularyItem("B", 10, 1, 365, line_id="X")]
    try:
        plan_ihtiyat(dup, budget=100, n_scenarios=10)
        raise AssertionError("should have raised")
    except ValueError:
        pass


def test_empty_name_refused_and_unique_names_unchanged():
    try:
        plan_ihtiyat([FormularyItem("  ", 10, 1, 365)],
                     budget=100, n_scenarios=10)
        raise AssertionError("should have raised")
    except ValueError:
        pass
    plan = plan_ihtiyat(items(6), budget=2000, n_scenarios=100)
    assert set(plan.buffer_days) == {f"Med {i}" for i in range(6)}


def test_free_line_gets_buffer_at_zero_spend():
    # Regression (0.4.0): unit_cost=0 (donated stock) is valid, but the
    # greedy loop skipped cost<=0 steps, so free lines got buffer only
    # by robbing a paid donor in the swap phase.
    free = FormularyItem("Donated", 20, 0.0, 365, 7, 0.4, "A", 2)
    paid = FormularyItem("Paid", 20, 2.0, 365, 7, 0.4, "B", 2)
    plan = plan_ihtiyat([free, paid], budget=0, n_scenarios=200)
    assert plan.spend == 0
    assert plan.buffer_days["Donated"] > 0
    assert plan.buffer_days["Paid"] == 0
    fresh = generate_scenarios([free, paid], 180, 1000, seed=42)
    assert evaluate([free, paid], plan.buffer_days, fresh)["interrupted"] \
        < evaluate([free, paid], {}, fresh)["interrupted"]
    # With a budget, free buffer costs nothing and spend stays exact.
    plan = plan_ihtiyat([free, paid], budget=1000, n_scenarios=200)
    assert plan.spend <= 1000 + 1e-6
    assert plan.buffer_days["Donated"] > 0


def test_invalid_inputs_refused_by_name():
    # Regression (0.4.0): current_stock_days was unchecked and NaN /
    # inf / bool / string values passed silently or crashed with
    # TypeError/AttributeError instead of a named ValueError.
    nan, inf = float("nan"), float("inf")
    base = dict(name="Base", demand_per_day=10, unit_cost=1,
                shelf_life_days=365, current_stock_days=14,
                fragility=0.2, supplier="S", criticality=1.0)
    bad = [("name", 123), ("name", None), ("line_id", 123),
           ("supplier", None), ("demand_per_day", nan),
           ("demand_per_day", inf), ("demand_per_day", True),
           ("demand_per_day", "10"), ("unit_cost", nan),
           ("unit_cost", -1), ("shelf_life_days", inf),
           ("current_stock_days", -1), ("current_stock_days", nan),
           ("current_stock_days", "14"), ("fragility", nan),
           ("fragility", True), ("criticality", nan),
           ("criticality", 0)]
    for field, value in bad:
        try:
            FormularyItem(**{**base, field: value}).validate()
            raise AssertionError(f"{field}={value!r} should have raised")
        except ValueError as exc:
            assert field in str(exc), (field, value, exc)
    FormularyItem(**base).validate()  # clean control passes
    FormularyItem(**{**base, "unit_cost": 0}).validate()  # free is valid


def test_plan_parameters_refused_by_name():
    nan, inf = float("nan"), float("inf")
    bad = [("budget", -1), ("budget", nan), ("budget", inf),
           ("budget", True), ("horizon_days", 0),
           ("horizon_days", nan), ("n_scenarios", 0),
           ("n_scenarios", 2.5), ("n_scenarios", True),
           ("correlation", 1.1), ("correlation", nan),
           ("step_days", 0), ("step_days", -2), ("step_days", inf)]
    for field, value in bad:
        kwargs = {"budget": 1000, "n_scenarios": 10, field: value}
        try:
            plan_ihtiyat(items(4), **kwargs)
            raise AssertionError(f"{field}={value!r} should have raised")
        except ValueError as exc:
            assert field in str(exc), (field, value, exc)


def test_clean_example_plan_unchanged():
    # Regression (0.4.0): no free lines -> plan identical to 0.3.0
    # (golden values from the pre-fix code / docs/free-cost.json
    # clean control: legacy reproduction == fixed, byte-identical).
    path = Path(__file__).resolve().parents[1] / "examples" / \
        "formulary_example.csv"
    plan = plan_ihtiyat(load_formulary_csv(path), budget=20000)
    assert abs(plan.spend - 19998.7) < 0.01
    assert plan.buffer_days["Heparin Sodium Injection"] == 46.0
    assert plan.buffer_days["Insulin Glargine"] == 48.0
    assert plan.buffer_days["Losartan Potassium Tablet"] == 96.0
    assert abs(plan.expected_interrupted_patient_days - 2111.1) < 0.1
