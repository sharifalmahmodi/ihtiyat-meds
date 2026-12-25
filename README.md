# Ihtiyat — احتياط · medicine-continuity buffer-stock platform

**Concentration alone anti-predicts medicine shortages. Budget-aware
buffer stock is the hedge a facility controls.** On 3,346 substances
from the December 2026 openFDA snapshot, the textbook Herfindahl
concentration index scores AUC **0.338** for current shortage listing
— worse than a coin flip — because listings concentrate in high-volume
sterile injectables with many labelers. Conditioning concentration on
manufacturing complexity lifts it to **0.771**, and a from-scratch
logistic model reaches **0.794** cross-validated. Ihtiyat then spends
a finite buffer budget with **IHTIYAT**, an original optimiser by
Sharif Ahmed Mohammed Musaed AL-MAHMODI that allocates buffer days
across a formulary under supplier-correlated interruptions, expiry
waste and clinical criticality: **14,895 interrupted patient-days vs
21,388 for uniform cover at the same budget (-30.4%)**, judged on
fresh scenarios never used for planning. It is a self-hosted,
offline-capable planning platform with an Arabic console and wall
sheet. It never prescribes or substitutes medicine.

![IHTIYAT vs baselines at the same budget](docs/screenshots/01-ihtiyat-vs-baselines.png)
*Rendered from the real evaluation output in `docs/evaluation.json`
(reproduce: `scripts/fetch_openfda.py` + `scripts/evaluate.py`).*

## Measured results (openFDA snapshot 2026-12-18; backtest disclosed)

| Question | Result |
|---|---|
| Current FDA shortage listings | 1,112; **41.6% unavailable or limited**; median listing age 2,068 days |
| Plain HHI concentration -> shortage listing | **AUC 0.338** (anti-predictive) |
| Sole-source rule | AUC 0.396 |
| Adapted fragility index (HHI + sterile complexity) | **AUC 0.771** |
| Logistic fragility model, 5-fold CV | **AUC 0.794** current listing, 0.797 unavailable/limited |
| IHTIYAT vs uniform days-of-cover, same budget | **14,895 vs 21,388** interrupted patient-days (-30.4%) |
| vs risk-per-cost ranking (strongest baseline) | 14,895 vs 16,492 (-9.7%) |
| vs fragility-rank / ABC spend-rank | 14,895 vs 26,625 / 32,450 |
| No buffer at all | 36,300 interrupted patient-days |
| Ablation: remove fragility signal | +1,232 interrupted patient-days (signal carries the win) |
| Ablation: remove correlation / expiry / swap | +19 / 0 / +1 — printed, near-neutral here |
| Free-cost lines (0.4.0) | donated lines (`unit_cost = 0`) now receive buffer at zero spend; on the example formulary with 6 of 16 lines free, interrupted patient-days 996.6 vs legacy-reproduction 1,933.8 planning / 960.6 vs 2,236.0 fresh, spend unchanged within budget; invalid inputs refused by field name (legacy silently accepted 23/52 grid cases) — `docs/free-cost.json` |
| Line identity (0.3.0) | duplicate-name lines (strengths/forms) are distinct stock lines; 0.2.0 collapsed them, understating spend 1.80x on the audit formulary — `docs/line-identity.json` |
| Scenario calibration (0.2.0) | marginal interruption probability = fragility p exactly (nested supplier severity); 0.1.0 mean deviation 0.0132, max 0.0403 on the example formulary — `docs/scenario-calibration.json` |

The optimiser is judged in simulation on an 80-line formulary built
from real scored substances (demand/cost modelled, seeded, disclosed
in `docs/benchmarks.md`); no facility pilot has run yet and none is
claimed. Fragility is a structural snapshot ranking, not a dated
shortage forecast.

![Structural fragility AUCs](docs/screenshots/02-fragility-auc.png)
![Arabic buffer sheet from a real plan run](docs/screenshots/03-arabic-buffer-sheet.png)
![Scenario calibration audit output](docs/screenshots/04-scenario-calibration.png)
*PIL rendering of the real `scripts/calibration_benchmark.py` output.*
![Line-identity audit output](docs/screenshots/05-line-identity.png)
*PIL rendering of the real `scripts/identity_benchmark.py` output.*
![Free-cost audit output](docs/screenshots/06-free-cost.png)
*PIL rendering of the real `scripts/free_cost_benchmark.py` output.*

Donated stock is a first-class line: a formulary line with
`unit_cost = 0` receives buffer days at zero spend, allocated by gain
ahead of paid steps (0.4.0 — before that, the greedy loop skipped
zero-cost steps and free lines were buffered only by robbing a paid
donor in the swap phase). Every formulary field and plan parameter is
validated with a field-naming refusal: NaN, infinity, booleans,
strings in numeric fields, negative current stock and out-of-range
fragility/correlation are rejected, never silently planned around.
Headline fragility AUCs and the 14,895 vs 21,388 backtest are
unchanged by 0.4.0, and a formulary with no free lines plans
byte-identically to 0.3.0 (clean control in `docs/free-cost.json`).

## Why this exists

Medicine shortages are chronic and mass-scale: 92.9% of surveyed
Yemeni pharmacists reported significant shortages; access was
disrupted for 95.8% of surveyed Sudanese pharmacies, with insulin in
fewer than 1 in 8 in some states; Libya has no national
shortage-surveillance system at all; even the US list carries 1,112
current listings with a median age over five years. Facilities cannot
fix global supply, but they choose where a finite buffer budget sits.
Incumbent practice — uniform days-of-cover, ABC/VED ranking — spends
that budget blind to correlated supplier failure, expiry and
criticality. Prediction models in the literature stop at a risk score
and assume sales/EHR data low-resource facilities do not have.
Ihtiyat starts from public regulator lists alone, then optimises the
one decision the facility fully controls.

## Quick start

```bash
pip install .
ihtiyat plan --formulary examples/formulary_example.csv --budget 20000 \
  --compare --arabic-sheet --facility "مستشفى المدينة"
python scripts/fetch_openfda.py data
ihtiyat score --ndc data/drug-ndc-0001-of-0001.json \
  --shortages data/shortages-0.json data/shortages-1.json
ihtiyat serve --port 8765   # Arabic console + API
```

Or `docker compose up`. Pure stdlib Python >= 3.10, no runtime
dependencies, works offline once snapshots are downloaded.

## System shape

Ingest (NDC directory + shortages snapshots, formulary CSV) ->
fragility scoring (adapted HHI + logistic model) -> IHTIYAT scenario
engine and optimiser -> SQLite store with snapshot fingerprints,
queued jobs and audit log -> HTTP API + Arabic RTL console, SDK, CLI,
Arabic wall sheet. Optional Bearer auth; /health and /metrics;
compose deployment with rollback by snapshot id. No patient data
exists anywhere in the schema — formularies are aggregate demand.

## Algorithms and provenance

Ready-made: HHI (used as-is, measured anti-predictive), logistic
regression (implemented from scratch). Adapted: HHI conditioned on
sterile complexity, prescription share and market scale
(0.338 -> 0.771). From scratch: **IHTIYAT** — Inventory Hedging
against Therapeutic Interruption Yielding Availability Targets —
correlated scenario engine, exact marginal-gain greedy with expiry
waste, swap improvement. Full table, complexity, failure modes and a
defence explanation: `docs/algorithms.md`. Prior art and the gap:
`docs/prior-art-and-market.md`. Scorecard vs the previous flagship
and harsh-judge answers: `docs/scorecard-and-harsh-judge.md`.

## Limits, stated plainly

- Structural fragility from one regulator snapshot; localise lists
  and re-score before buying. Cross-sectional, not a forecast.
- Optimiser evidence is simulation with modelled demand/cost; a
  facility pilot is the next step. Greedy+swap optimality gap is
  unmeasured.
- Planning fragility scale (x8 snapshot probability) is a disclosed
  parameter to sweep, not an observed interruption rate.
- Planning tool only: no prescribing, substitution or dispensing.

## Who pays, honestly

Hospital and pharmacy-network procurement and NGO medical-supply
programmes already spend on buffer stock and lose it to expiry and
misallocation. Core is MIT and self-hosted; livelihood path is paid
deployment, regulator-list localisation and formulary onboarding.
No customers, users or revenue are claimed.

Development was AI-assisted; design, algorithm and claims are the
maintainer's, and every number above reproduces from
`scripts/evaluate.py` or a test. 25 tests, CI on Python 3.10-3.12.
MIT licence. Cite via CITATION.cff.
