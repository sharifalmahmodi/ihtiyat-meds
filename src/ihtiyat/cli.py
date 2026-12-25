"""Command line: score substances, plan buffer stock, landscape, serve."""
from __future__ import annotations

import argparse
import json
import sys

from .analytics import landscape
from .fragility import (FragilityModel, adapted_fragility_index, auc,
                        cross_validated_auc, plain_hhi)
from .ihtiyat import compare_plans, plan_ihtiyat
from .ingest import (attach_shortage_labels, load_formulary_csv,
                     load_ndc_substances, load_shortages)
from .report import arabic_plan_sheet
from .store import Store


def _print(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="ihtiyat",
        description="Medicine-continuity buffer-stock platform "
                    "(planning tool only, never prescribing).")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("score", help="fragility-score substances from "
                                     "openFDA NDC + shortages snapshots")
    p.add_argument("--ndc", required=True)
    p.add_argument("--shortages", nargs="+", required=True)
    p.add_argument("--db", default="ihtiyat.db")
    p.add_argument("--top", type=int, default=25)

    p = sub.add_parser("plan", help="IHTIYAT buffer plan for a formulary CSV")
    p.add_argument("--formulary", required=True)
    p.add_argument("--budget", type=float, required=True)
    p.add_argument("--horizon-days", type=int, default=180)
    p.add_argument("--scenarios", type=int, default=400)
    p.add_argument("--compare", action="store_true")
    p.add_argument("--arabic-sheet", action="store_true")
    p.add_argument("--facility", default="منشأة صحية")

    p = sub.add_parser("landscape", help="shortage landscape statistics")
    p.add_argument("--shortages", nargs="+", required=True)

    p = sub.add_parser("serve", help="API + Arabic console")
    p.add_argument("--db", default="ihtiyat.db")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)

    args = parser.parse_args(argv)

    if args.command == "score":
        substances = load_ndc_substances(args.ndc)
        _, current, unavailable = load_shortages(args.shortages)
        attach_shortage_labels(substances, current, unavailable)
        labels = [1 if s.in_current_shortage else 0 for s in substances]
        model = FragilityModel().fit(substances, labels)
        ranked = sorted(substances, key=model.predict, reverse=True)
        store = Store(args.db)
        store.add_snapshot("openfda", substances)
        _print({
            "substances": len(substances),
            "in_current_shortage": int(sum(labels)),
            "plain_hhi_auc": round(auc([plain_hhi(s) for s in substances],
                                       labels), 4),
            "adapted_index_auc": round(auc(
                [adapted_fragility_index(s) for s in substances],
                labels), 4),
            "logistic_cv": cross_validated_auc(substances, labels),
            "coefficients": model.coefficients(),
            "top_fragile": [
                {**s.to_dict(), "fragility": round(model.predict(s), 4)}
                for s in ranked[:args.top]],
            "note": "Structural fragility from a snapshot, not a dated "
                    "shortage forecast.",
        })
    elif args.command == "plan":
        try:
            items = load_formulary_csv(args.formulary)
            plan = plan_ihtiyat(items, args.budget, args.horizon_days,
                                args.scenarios)
            result = plan.to_dict()
            if args.compare:
                result["comparison_fresh_scenarios"] = compare_plans(
                    items, args.budget, args.horizon_days, args.scenarios)
        except ValueError as exc:
            # Named refusal (invalid formulary line or plan parameter),
            # not a traceback: exit 3 with the field-naming message.
            print(f"error: {exc}", file=sys.stderr)
            return 3
        if args.arabic_sheet:
            print(arabic_plan_sheet(plan, items, args.facility))
        _print(result)
    elif args.command == "landscape":
        records, _, _ = load_shortages(args.shortages)
        _print(landscape(records))
    elif args.command == "serve":
        from .server import serve
        serve(Store(args.db), args.host, args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
