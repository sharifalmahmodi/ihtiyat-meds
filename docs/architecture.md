# Architecture

Layers (all stdlib Python, no runtime dependencies, offline-capable):

- `ingest` — openFDA NDC directory + shortages snapshots -> substance
  aggregates; facility formulary CSV with validation.
- `fragility` — plain HHI baseline, adapted fragility index,
  from-scratch logistic model, AUC + CV calibration.
- `ihtiyat` — IHTIYAT scenario engine, greedy + swap optimiser,
  uniform/ranked baselines, fresh-scenario comparison.
- `analytics` — shortage landscape (availability, forms, categories,
  stated reasons, listing age).
- `store` — SQLite snapshots/substances/jobs/audit with snapshot
  fingerprints; no patient data anywhere in the schema.
- `worker` — queued plan jobs with failure surfaced in the job row.
- `server` — HTTP API + Arabic RTL console, optional Bearer token,
  /health and /metrics.
- `client` — SDK; `cli` — score/plan/landscape/serve; `report` —
  Arabic wall sheet.

Deployment: `pip install .` or docker compose (single container,
SQLite volume). Rollback: the store is one SQLite file; snapshots are
fingerprinted and append-only, so reverting is restoring the file or
ignoring newer snapshot ids. Migration: schema is created with
IF NOT EXISTS; new columns ship with a CHANGELOG note and a backfill
in store.py. Observability: audit log table, job status/result rows,
/metrics job counter, structured JSON errors with job ids.
