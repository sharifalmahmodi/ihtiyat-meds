# Algorithms: provenance, adaptation, and the original IHTIYAT

| Component | Origin | What changed here | Measured before/after |
|---|---|---|---|
| Herfindahl-Hirschman Index (HHI) | Ready-made (antitrust economics) | Used as-is over labeler product shares per substance | AUC 0.338 for current shortage listing — anti-predictive, shipped as a documented baseline, never as advice |
| Adapted fragility index | Ready-made HHI, adapted | Concentration conditioned on sterile/injectable form, prescription share and market scale; effective-supplier discount instead of raw concentration | AUC 0.338 -> 0.771 on identical 3,346 substances and labels |
| Logistic fragility model | Ready-made method, implemented from scratch | Pure-Python gradient descent, standardised structural features, L2; retrainable offline on any regulator list | 5-fold CV AUC 0.794 (current listing), 0.797 (unavailable/limited); quintile calibration in evaluation.json |
| **IHTIYAT** | **From scratch, by Sharif Ahmed Mohammed Musaed AL-MAHMODI** | See below | Interrupted patient-days 14,977 vs 21,893 uniform-days, 16,625 risk-per-cost rank, same budget, fresh scenarios |

## Why plain concentration misleads for medicines

Shortage listing concentrates in high-volume sterile injectables:
825 of 1,112 current FDA listings are injections, and listed substances
have *more* labelers (median 6) than unlisted ones (median 2). A
sole-source oral tablet from one small labeler is rarely listed; a
heparin or anaesthetic made by many firms, each running sterile lines
under good-manufacturing-practice scrutiny, is. Any fragility score
that reads concentration alone therefore points backwards — measured,
not asserted (HHI AUC 0.338, sole-source AUC 0.396). The adaptation
conditions concentration on manufacturing complexity and market scale,
which is where the signal actually lives.

## IHTIYAT (original)

**Inventory Hedging against Therapeutic Interruption Yielding
Availability Targets.**

Problem: choose extra buffer days per formulary line under a cash
budget, shelf-life waste, and supplier-correlated interruptions, to
maximise criticality-weighted covered patient-days over a horizon.
ABC/VED ranking and uniform days-of-cover — the incumbent practice —
rank lines independently and cannot price correlation, expiry or
diminishing returns across the portfolio. Shortage-prediction models
in the literature stop at a risk score; none allocates a facility's
buffer budget under these constraints for low-resource settings
without sales/EHR data (see prior-art-and-market.md).

Method: (1) correlated scenario engine — supplier-level shocks shared
across that supplier's lines plus idiosyncratic shocks, lognormal
outage lengths, marginals calibrated to per-line fragility (exact for
homogeneous supplier groups; in mixed groups the shared shock lifts
low-fragility lines toward the supplier mean, documented behaviour);
(2) exact marginal-gain greedy in 2-day steps — the objective is
separable per line given scenarios, so each step's gain is computed
from that line's own outage list, with expiry waste charged beyond
shelf life; (3) pairwise swap improvement. Complexity O(K*N*H) for K
steps, N lines, H mean scenario hits per line; scenario count is the
accuracy dial and is reported with every plan.

Evidence (docs/evaluation.json, reproduce with scripts/evaluate.py):
at a budget equal to 20 uniform days of cover on an 80-line formulary
built from real scored substances, judged on 2,000 fresh scenarios
never used for planning: IHTIYAT 14,977 interrupted patient-days vs
uniform 21,893 (-31.6%), risk-per-cost rank 16,625 (-9.9%),
fragility-rank 27,410, ABC spend-rank 33,088, no buffer 37,000.
Ablations at the same budget: removing the fragility signal costs
+1,066 interrupted patient-days (the signal carries the win);
removing correlation modelling +86; expiry-waste and swap terms are
near-neutral on this formulary (+0.5 and +0.3) and are printed as
such — they bind on short-shelf-life formularies, not this one.

Failure modes: fragility mis-scaling (sweep the scale; the plan is
only as good as its interruption probabilities), demand/cost inputs
that do not match the facility, supplier labels that hide a shared
upstream importer, and outage lengths far beyond the lognormal
median (sensitivity: median 30d -> 8,105; 75d -> 27,145 interrupted
patient-days under the same plan family).

Defence in one breath: "Concentration alone anti-predicts medicine
shortages, so I condition it on sterile complexity; then IHTIYAT
spends a finite buffer budget where correlated interruption actually
removes patient-days, and on fresh scenarios it removes a third of
the interruption that uniform cover leaves."
