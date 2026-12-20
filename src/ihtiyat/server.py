"""HTTP API + Arabic RTL operations console (stdlib http.server).

Auth: optional Bearer token (IHTIYAT_TOKEN).  The console is read-only
Arabic-first; planning runs through the API/CLI so every number is
reproducible.  No endpoint accepts patient identity or clinical data.
"""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .worker import process_one

CONSOLE = """<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>Ihtiyat — احتياط: استمرارية الأدوية</title>
<style>body{font-family:system-ui,sans-serif;margin:2rem;background:#f4f7f4;color:#14201a}
.card{background:#fff;border:1px solid #d7e2d7;border-radius:12px;padding:1rem 1.25rem;margin:1rem 0}
table{border-collapse:collapse}td,th{border:1px solid #d7e2d7;padding:.35rem .7rem}
.badge{background:#166534;color:#fff;border-radius:999px;padding:.1rem .6rem}</style></head>
<body><h1>Ihtiyat احتياط <span class="badge">IHTIYAT</span></h1>
<p>منصة تخطيط مخزون احتياطي للأدوية: أيّ خطوط القائمة تحميها الميزانية أولًا
عند انقطاع مورد، مع حساب ترابط الأعطال وتاريخ الصلاحية.
أداة تخطيط مخزون فقط — لا تصف علاجًا ولا تستبدل قرار الصيدلي.</p>
<div class="card"><h2>لقطات قوائم النقص</h2><div id="snaps">…</div></div>
<div class="card"><h2>آخر خطط الاحتياطي</h2><div id="jobs">…</div></div>
<script>
async function load(){
 const s=await(await fetch('/api/snapshots')).json();
 document.getElementById('snaps').innerHTML='<table><tr><th>الاسم</th><th>المواد</th><th>في قائمة النقص</th></tr>'+
  s.snapshots.map(x=>`<tr><td>${x.name}</td><td>${x.n_substances}</td><td>${x.n_in_shortage}</td></tr>`).join('')+'</table>';
 const j=await(await fetch('/api/jobs')).json();
 document.getElementById('jobs').innerHTML=j.jobs.slice(0,5).map(x=>{
   let r={}; try{r=JSON.parse(x.result||'{}')}catch(e){}
   return `<p>${x.kind} — ${x.status}`+(r.expected_interrupted_patient_days!==undefined?` | انقطاع متوقع ${r.expected_interrupted_patient_days} يوم مريض | منفق ${r.spend}`:'')+'</p>'}).join('')||'لا خطط بعد';}
load();</script></body></html>"""


def make_handler(store, token=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else (
                json.dumps(body, ensure_ascii=False).encode()
                if ctype == "application/json" else body.encode())
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _auth_ok(self):
            return token is None or \
                self.headers.get("Authorization") == f"Bearer {token}"

        def do_GET(self):
            if self.path == "/":
                return self._send(200, CONSOLE, "text/html")
            if self.path == "/health":
                return self._send(200, {"status": "ok", "service": "ihtiyat",
                                        "time": time.time()})
            if self.path == "/metrics":
                jobs = store.list_jobs(1000)
                return self._send(
                    200, f"# ihtiyat jobs\nihtiyat_jobs_total {len(jobs)}\n",
                    "text/plain")
            if not self._auth_ok():
                return self._send(401, {"error": "unauthorized"})
            if self.path == "/api/snapshots":
                return self._send(200, {"snapshots": store.list_snapshots()})
            if self.path == "/api/substances":
                return self._send(200, {"substances": store.substances()})
            if self.path == "/api/jobs":
                return self._send(200, {"jobs": store.list_jobs(20)})
            if self.path.startswith("/api/jobs/"):
                job = store.job(int(self.path.rsplit("/", 1)[1]))
                return self._send(200 if job else 404,
                                  job or {"error": "not found"})
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            if not self._auth_ok():
                return self._send(401, {"error": "unauthorized"})
            length = int(self.headers.get("Content-Length") or 0)
            try:
                payload = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return self._send(400, {"error": "invalid JSON"})
            if self.path == "/api/plan":
                if "items" not in payload or "budget" not in payload:
                    return self._send(
                        400, {"error": "items and budget are required"})
                job_id = store.enqueue("plan", payload)
                try:
                    result = process_one(store, job_id)
                except Exception as exc:
                    return self._send(422, {"error": str(exc),
                                            "job_id": job_id})
                return self._send(200, {"job_id": job_id, "plan": result})
            return self._send(404, {"error": "not found"})

    return Handler


def serve(store, host="127.0.0.1", port=8765):
    token = os.environ.get("IHTIYAT_TOKEN") or None
    server = ThreadingHTTPServer((host, port), make_handler(store, token))
    print(f"Ihtiyat console on http://{host}:{port} (auth "
          f"{'on' if token else 'off'})")
    server.serve_forever()
