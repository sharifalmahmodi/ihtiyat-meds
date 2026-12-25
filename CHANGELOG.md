# Changelog
## 0.4.0 — 2026-12-25
Free-cost lines + input validation. `unit_cost = 0` (donated stock)
was valid but the greedy loop skipped every `cost <= 0` step, so free
lines received buffer only by robbing a paid donor in the swap phase.
Zero-cost steps are now allocated by gain (infinite gain-per-cost,
same horizon cap and gain > 0 stopping rule); spend accounting exact.
Measured on the example formulary with every 3rd line (6 of 16) set
free, budget 20,000 (legacy = faithful in-script reproduction of the
0.3.0 loop): free-line buffer 180 -> 778 days total, interrupted
patient-days 1,933.8 -> 996.6 on planning scenarios (-48.5%) and
2,236.0 -> 960.6 on fresh seed-99 scenarios (-57.0%), spend
19,999.4 -> 19,996.8. Validation: every formulary field is now
type/range-checked (finite real numbers; bool/string/NaN/inf refused;
`current_stock_days` checked for the first time) and plan parameters
(budget, horizon, n_scenarios, correlation, step_days) are validated,
all with field-naming ValueErrors — on a 52-case one-field grid legacy
silently accepted 23 and crashed inconsistently on 12; fixed refuses
52/52 by name (plan-parameter grid 20/20). CLI `plan` refusals exit 3
with the message instead of a traceback. Clean control (no free
lines): buffer and spend byte-identical to legacy; headline AUC /
backtest metrics unchanged. `scripts/free_cost_benchmark.py`,
`docs/free-cost.json`, screenshot 06. Four new tests (25 total).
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
