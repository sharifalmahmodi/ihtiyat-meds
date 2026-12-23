# ADR 0003 — Nested supplier severity for scenario calibration (0.2.0)

## Context
The scenario engine claimed each line's marginal interruption
probability equals its fragility p. The 0.1.0 construction drew one
supplier shock with probability correlation*mean(p of the supplier's
lines) and hit every line of that supplier, while the idiosyncratic
remainder was computed as if the supplier channel were correlation*p_i.
Measured analytically on examples/formulary_example.csv (correlation
0.6): mean |marginal - p| = 0.0132, max 0.0403 (heparin, p=0.42,
marginal 0.380). In a heterogeneous stress (one supplier, p in
{0.05, 0.5}) a p=0.05 line had marginal 0.182 — the engine
systematically over-hit robust lines and under-hit the most fragile
line of each supplier, biasing buffer away from where it is needed.

## Decision
Nested supplier severity: draw one shared uniform U_sup per supplier
per scenario; line i is supplier-hit iff U_sup < correlation * p_i.
The supplier channel probability is then exactly correlation*p_i, the
idiosyncratic remainder makes the marginal exactly p_i, and the shared
U keeps same-supplier hits positively correlated (median joint-hit
lift 3.0x the independent product on the example formulary; a severe
shock takes the fragile lines first, then the rest).

## Consequences
Headline backtest re-run under calibrated scenarios: 14,895 vs 21,388
uniform (-30.4%, was -31.6% under the miscalibrated engine — the old
headline was slightly flattering and is corrected, not kept).
scripts/calibration_benchmark.py + docs/scenario-calibration.json
record before/after; two regression tests pin marginal calibration
and retained correlation.
