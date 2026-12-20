"""Job worker: buffer plans and fragility scoring as queued jobs."""
from __future__ import annotations

from .domain import FormularyItem
from .ihtiyat import compare_plans, plan_ihtiyat


def items_from_payload(payload):
    return [FormularyItem(**row) for row in payload["items"]]


def process_one(store, job_id):
    job = store.job(job_id)
    if not job:
        raise KeyError(f"job {job_id} not found")
    import json
    payload = json.loads(job["payload"])
    try:
        if job["kind"] == "plan":
            items = items_from_payload(payload)
            plan = plan_ihtiyat(
                items, budget=float(payload["budget"]),
                horizon_days=int(payload.get("horizon_days", 180)),
                n_scenarios=int(payload.get("n_scenarios", 400)))
            result = plan.to_dict()
            if payload.get("compare"):
                result["comparison"] = compare_plans(
                    items, float(payload["budget"]),
                    int(payload.get("horizon_days", 180)))
        else:
            raise ValueError(f"unknown job kind {job['kind']}")
        store.finish_job(job_id, result, "done")
        store.audit("job.done", f"id={job_id} kind={job['kind']}")
        return result
    except Exception as exc:  # surfaced in job row, never swallowed
        store.finish_job(job_id, {"error": str(exc)}, "failed")
        store.audit("job.failed", f"id={job_id} error={exc}")
        raise
