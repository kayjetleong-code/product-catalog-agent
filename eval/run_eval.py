"""Top-1 accuracy of the hybrid search against eval/queries.json.

Usage:
    python -m eval.run_eval                 # current config
    python -m eval.run_eval --baseline      # upstream CatalogService keyword ranking
    python -m eval.run_eval --set w_semantic=0.5 --set auto_select_margin=0.1
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

from app.services.catalog import CatalogClient
from app.services.search import HybridSearcher, ScoringConfig

QUERIES = Path(__file__).resolve().parent / "queries.json"


def run(config: ScoringConfig, baseline: bool = False) -> dict:
    client = CatalogClient()
    searcher = HybridSearcher(client, config)
    rows = []
    for item in json.loads(QUERIES.read_text(encoding="utf-8")):
        q, expected = item["query"], item["expected_id"]
        if baseline:
            res = client.keyword_search(q, limit=1)
            got, status = (res[0]["id"] if res else None), "-"
        else:
            hits = searcher.search(q)
            got = hits[0].product["id"] if hits else None
            status = searcher.decide(hits)
        rows.append({"query": q, "expected": expected, "got": got, "status": status, "ok": got == expected})
    return {"rows": rows, "correct": sum(r["ok"] for r in rows), "total": len(rows)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    args = ap.parse_args()
    cfg = ScoringConfig()
    for kv in args.set:
        k, v = kv.split("=", 1)
        cfg = replace(cfg, **{k: v if k == "semantic_backend" else float(v)})

    result = run(cfg, baseline=args.baseline)
    label = "upstream keyword baseline" if args.baseline else str(cfg)
    print(label)
    print(f"top-1: {result['correct']}/{result['total']}")
    wrong_auto = [r for r in result["rows"] if r["status"] == "selected" and not r["ok"]]
    if not args.baseline:
        auto = sum(r["status"] == "selected" for r in result["rows"])
        print(f"auto-selected: {auto}, of which wrong: {len(wrong_auto)}")
    print("failing queries:")
    for r in result["rows"]:
        if not r["ok"]:
            flag = "  <-- auto-selected wrong product" if r in wrong_auto else ""
            print(f'  - "{r["query"]}": expected {r["expected"]}, got {r["got"]} [{r["status"]}]{flag}')


if __name__ == "__main__":
    main()
