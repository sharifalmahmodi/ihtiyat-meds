"""Load numbers: plan throughput and API request rate (local, seeded)."""
import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ihtiyat.domain import FormularyItem
from ihtiyat.ihtiyat import plan_ihtiyat
from ihtiyat.server import make_handler
from ihtiyat.store import Store
from http.server import ThreadingHTTPServer


def main():
    items = [FormularyItem(name=f"Item {i}", demand_per_day=5 + i % 20,
                           unit_cost=0.5 + (i % 7), shelf_life_days=365,
                           current_stock_days=14,
                           fragility=0.03 + (i % 10) * 0.03,
                           supplier=f"Supplier {i % 12}")
             for i in range(80)]
    start = time.time()
    for _ in range(5):
        plan_ihtiyat(items, budget=20000, n_scenarios=400)
    plan_seconds = (time.time() - start) / 5
    store = Store(":memory:")
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store))
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    payload = json.dumps({"items": [it.__dict__ for it in items[:20]],
                          "budget": 5000, "compare": False}).encode()
    start = time.time()
    n = 20
    for _ in range(n):
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/plan", data=payload,
            headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=30).read()
    api_seconds = (time.time() - start) / n
    server.shutdown()
    print(json.dumps({
        "plan_80_items_400_scenarios_seconds": round(plan_seconds, 3),
        "plans_per_second": round(1 / plan_seconds, 2),
        "api_plan_20_items_seconds": round(api_seconds, 3),
        "api_plans_per_second": round(1 / api_seconds, 2),
    }, indent=2))


if __name__ == "__main__":
    main()
