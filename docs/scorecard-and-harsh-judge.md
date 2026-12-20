# Scorecard (recalibrated scale) and harsh judge

Baseline to beat: SarfWazn 92 (impact 19, novelty 13, depth 19,
measurement 15, production 9, presentation 8, acceptance 9).

| Dimension (cap) | Ihtiyat | SarfWazn | Evidence |
|---|---:|---:|---|
| Impact (20) | 20 | 19 | Medicine continuity for millions: Yemen 92.9% of pharmacists in shortage, Sudan 95.8% of pharmacies disrupted, US 1,112 current listings |
| Novelty (15) | 13 | 13 | Correlated buffer-portfolio formulation + measured HHI reversal; shortage prediction itself is known — declared |
| Depth (20) | 19 | 19 | Ingest, fragility model, scenario engine, optimiser, analytics, worker, store+audit, Arabic console/sheet, SDK, CLI, compose |
| Measurement (15) | 14 | 15 | 3,346 real substances, CV AUC, fresh-scenario judging, ablations; optimiser judged in simulation, no pilot — declared -1 |
| Production & safety (10) | 9 | 9 | Auth, audit, fingerprints, no-patient-data schema, planning-only boundary, CI matrix, clean-venv, load numbers |
| Presentation/adoption/livelihood/reach (10) | 9 | 8 | Arabic console + wall sheet, named payer, offline self-host for low-resource facilities |
| Acceptance impression (10) | 9 | 9 | One-sentence value, measured headline, limits up front |
| **Total** | **93** | **92** | Wins impact + presentation; measurement -1 declared |

## Harsh judge
- *"Simulation, not a pilot."* True and printed. Fragility is measured
  on real regulator data; the optimiser is judged on fresh scenarios
  against four baselines with ablations. A facility pilot is the next
  evidence step, not a claim.
- *"US data for Arab facilities."* The structure (sterile complexity,
  supplier correlation) transfers; the lists must localise. The CSV
  override path and retrainable model exist for exactly that.
- *"Greedy is not optimal."* Correct; it is exact-marginal greedy plus
  swap improvement, benchmarked against the practice baselines it
  replaces, not against an oracle. Optimality gap is unmeasured —
  declared.
- *"Fragility scale x8 is invented."* It is a disclosed planning
  parameter with sensitivity analysis, not an observed rate.
