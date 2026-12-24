# Changelog
## 0.3.0 — 2026-12-24
Line-identity fix: formulary lines sharing one generic name (strengths,
forms, suppliers) collapsed into a single buffer entry — spend was
charged for one line while buffer days were applied to every same-name
line (measured on a duplicate-name formulary: reported 19,999.8 vs true
36,086.8, 1.80x; 36.8% of openFDA NDC substances have >=2 dosage
forms). Each line now has a stable key: explicit `line_id` (CSV column
or API field, must be unique) or the name with `[2]`, `[3]` suffixes
for repeats; unique-name formularies are unchanged. Empty names
refused. `scripts/identity_benchmark.py`, `docs/line-identity.json`,
screenshot 05. Three new tests (21 total).
## 0.2.0 — 2026-12-23
Scenario-calibration fix: nested supplier severity replaces the
all-lines supplier shock, so each line's marginal interruption
probability equals its fragility exactly (0.1.0 mean deviation 0.0132,
max 0.0403 on the example formulary; ADR 0003,
docs/scenario-calibration.json). Headline backtest re-run under
calibrated scenarios: 14,895 vs 21,388 uniform (-30.4%). Two new
regression tests (18 total).
## 0.1.0 — 2026-12-21
First release: IHTIYAT correlated buffer-stock optimiser, structural
fragility scoring (adapted HHI + from-scratch logistic model) on
openFDA NDC/shortages snapshots, shortage-landscape analytics, Arabic
console + wall sheet, SDK/CLI, ingest/evaluation/load scripts, tests.
Plain HHI and sole-source rules measured as anti-predictive baselines
and documented, not shipped as advice.
