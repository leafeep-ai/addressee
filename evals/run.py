"""Score a judge on the labeled cases in ``cases.json``.

    python evals/run.py examples.anthropic_judge:claude_judge

The argument is ``module:function`` for any judge, so the same cases score any model. Every
case is an untagged message, which is the only kind the judge ever sees: mentions, DMs and
the other clear cases are settled by rules and are covered by the unit tests instead.
"""

from __future__ import annotations

import argparse
import importlib
import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

from addressee import Agent, Router

HERE = Path(__file__).parent


def load_judge(path: str):
    module, _, name = path.partition(":")
    sys.path.insert(0, str(HERE.parent))
    return getattr(importlib.import_module(module), name)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("judge", help="module:function of the judge to score")
    parser.add_argument("--only", help="run only cases whose id or category contains this text")
    parser.add_argument("--save", help="write the full results to this JSON file")
    args = parser.parse_args()

    data = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    judge = load_judge(args.judge)
    timings: list[float] = []

    def timed(ask):
        start = time.perf_counter()
        try:
            return judge(ask)
        finally:
            timings.append(time.perf_counter() - start)

    router = Router([Agent(a["name"], a.get("about", ""), tuple(a.get("aliases", ()))) for a in data["agents"]], timed)
    cases = [c for c in data["cases"] if not args.only or args.only in c["id"] or args.only in c["category"]]

    rows, by_category = [], defaultdict(lambda: [0, 0])
    for case in cases:
        decision = router.route(
            case["text"], sender=case["sender"], last=case["last"], history=[tuple(x) for x in case["history"]]
        )
        got = decision.agent or "nobody"
        ok = got == case["expect"] and decision.by == "judge"
        by_category[case["category"]][0] += ok
        by_category[case["category"]][1] += 1
        rows.append({**case, "got": got, "by": decision.by, "note": decision.note, "ok": ok})
        if not ok:
            print(f"  miss {case['id']}: expected {case['expect']}, got {got} (by {decision.by}) :: {case['text']}")

    right, total = sum(r["ok"] for r in rows), len(rows)
    print()
    for category, (ok, n) in by_category.items():
        print(f"  {category:22} {ok:>2}/{n}")
    print(f"  {'total':22} {right:>2}/{total}  ({right / total:.1%})")
    if timings:
        ordered = sorted(timings)
        p95 = ordered[min(len(ordered) - 1, round(0.95 * (len(ordered) - 1)))]
        print(f"  latency per call       median {statistics.median(ordered) * 1000:.0f} ms, p95 {p95 * 1000:.0f} ms")
    if args.save:
        summary = {"judge": args.judge, "right": right, "total": total, "by_category": dict(by_category), "cases": rows}
        Path(args.save).write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if right == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
