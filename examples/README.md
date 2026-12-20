# Examples

`formulary_example.csv` uses real medicine names (several appear on the
December 2026 FDA shortage list) with **modelled** demand, cost, shelf
life, fragility and supplier labels for demonstration. It is not observed
facility data. Replace every number with your own stock records before
planning real purchases; fragility can come from `ihtiyat score` on your
regulator's lists, scaled to your planning horizon (see
docs/benchmarks.md for the scaling used in the published backtest).

Run:

```bash
ihtiyat plan --formulary examples/formulary_example.csv --budget 20000 \
  --compare --arabic-sheet --facility "مستشفى المدينة"
```
