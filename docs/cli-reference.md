# CLI reference

```
ihtiyat score --ndc drug-ndc-0001-of-0001.json --shortages shortages-0.json shortages-1.json [--top 25] [--db ihtiyat.db]
ihtiyat plan --formulary examples/formulary_example.csv --budget 20000 [--horizon-days 180] [--scenarios 400] [--compare] [--arabic-sheet] [--facility NAME]
ihtiyat landscape --shortages shortages-0.json shortages-1.json
ihtiyat serve [--db ihtiyat.db] [--host 127.0.0.1] [--port 8765]
```

API: `GET /` Arabic console, `GET /health`, `GET /metrics`,
`GET /api/snapshots`, `GET /api/substances`, `GET /api/jobs`,
`POST /api/plan {items, budget, horizon_days, compare}`.
Optional Bearer auth via IHTIYAT_TOKEN. SDK: ihtiyat.client.IhtiyatClient.
