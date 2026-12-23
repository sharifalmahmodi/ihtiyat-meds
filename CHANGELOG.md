# Changelog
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
