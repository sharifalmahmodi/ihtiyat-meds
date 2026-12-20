"""Small SDK client for a self-hosted Ihtiyat server (stdlib only)."""
from __future__ import annotations

import json
import urllib.request


class IhtiyatClient:
    def __init__(self, base_url="http://127.0.0.1:8765", token=None):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _request(self, method, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(self.base_url + path, data=data,
                                     method=method)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())

    def health(self):
        return self._request("GET", "/health")

    def snapshots(self):
        return self._request("GET", "/api/snapshots")

    def plan(self, items, budget, horizon_days=180, compare=True):
        """items: list of dicts matching FormularyItem fields."""
        return self._request("POST", "/api/plan", {
            "items": items, "budget": budget,
            "horizon_days": horizon_days, "compare": compare})

    def jobs(self):
        return self._request("GET", "/api/jobs")
