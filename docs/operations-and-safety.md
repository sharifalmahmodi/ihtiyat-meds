# Operations and safety

- Planning tool only. Ihtiyat allocates buffer stock; it never
  prescribes, substitutes, doses or dispenses. Every Arabic sheet and
  console page carries that boundary. Therapeutic substitution during
  a shortage is a clinician/pharmacist decision outside this system.
- No patient data: formularies are aggregate demand lines; the schema
  has nowhere to put a patient. Keep it that way in contributions.
- Fragility is structural and snapshot-based; re-score when the
  regulator list updates and sweep the planning scale before buying.
- Before purchasing on a plan: verify supplier identity (shared
  upstream importers hide correlation), shelf life on delivery, and
  storage capacity/cold chain for the buffer volume.
- Auth: set IHTIYAT_TOKEN before exposing the API; TLS at your proxy.
- Runbook: snapshot ingest failure -> keep serving the previous
  fingerprinted snapshot; plan job failure -> error is in the job row
  and audit log; database growth -> snapshots are append-only, prune
  old snapshot ids after exporting.
- Rollback: restore the SQLite file or pin an older snapshot id.
