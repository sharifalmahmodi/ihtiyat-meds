# Benchmarks and evaluation design

Reproduce: `python scripts/fetch_openfda.py data && python
scripts/evaluate.py data docs/evaluation.json`. Load numbers:
`python scripts/load_test.py` (docs/load.json: 80-line/400-scenario
plan ~1.1s, API plan ~12/s local).

## Fragility scoring

- Universe: 139,029 NDC directory records -> 3,346 single-ingredient
  finished human substances. Combination products are excluded
  (substance-level attribution would be ambiguous) — declared.
- Labels: substance appears in a Current FDA shortage listing
  (81 matched) or with unavailable/limited availability (71).
  Listings whose substance name matches no single-ingredient product
  (salts/combinations) are excluded from scoring — the matched set
  is a subset and the AUCs describe that subset.
- This is a cross-sectional structural score, not a dated forecast:
  features and labels come from the same snapshot, and labeler counts
  can themselves move during a shortage. The claim is ranking quality
  for planning, validated by 5-fold CV and quintile calibration.
- Baselines on identical labels: plain HHI 0.338, sole-source 0.396,
  injectable-only 0.725, adapted index 0.771, logistic CV 0.794.

## Buffer-plan backtest

- Formulary: 40 highest-fragility + 40 sampled substances; real
  names, fragility and top-labeler-as-supplier; demand, unit cost,
  shelf life and criticality are modelled (seeded, disclosed in
  evaluation.json). Planning fragility = clip(8 x snapshot
  probability, 0.02, 0.65) over a 180-day horizon — a planning
  assumption to sweep, not an observed interruption rate.
- Planning uses 400 scenarios (seed 11); judging uses 2,000 fresh
  scenarios (seed 99) so no method wins by overfitting its own draws.
- Budgets equal 10/20/40 uniform days of cover; IHTIYAT wins at all
  three (interrupted patient-days 21,271 / 14,977 / 7,737 vs uniform
  28,720 / 21,893 / 12,008).
- What this does not show: real facility outcomes. No pilot has run;
  the simulation is the evidence until one does, and the README says so.
