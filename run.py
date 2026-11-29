"""Grade all nine transcripts.

  python3 run.py                     # 5 iterations, new run folder
  python3 run.py --iterations 1      # quick smoke run
  python3 run.py --run results/<id>  # reuse a run folder: cached Claude answers are not re-requested

Writes results/<run>/raw/*.json (every Claude call), results.json, and then calls report.py.
"""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from evals import checks, judge, ledger, rules, verdict
from evals.llm import MODEL, call
from evals.parse import parse

ROOT = Path(__file__).parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--iterations", type=int, default=5)
    ap.add_argument("--run", type=str, default=None)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    transcripts = json.loads((ROOT / "data/transcripts.json").read_text())
    rubric = json.loads((ROOT / "data/rubric.json").read_text())
    golden = json.loads((ROOT / "data/answer_key.json").read_text())
    variants = json.loads((ROOT / "data/variants.json").read_text())["variants"]

    run_dir = Path(args.run) if args.run else ROOT / "results" / datetime.now(timezone.utc).strftime("run_%Y%m%d_%H%M%S")
    raw = run_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    n = args.iterations

    parsed = {tid: parse(text) for tid, text in transcripts.items()}
    parsed |= {vid: parse(v["text"]) for vid, v in variants.items()}
    code = {tid: checks.run_all(t) for tid, t in parsed.items()}

    # Build every Claude call up front, then run them in parallel.
    jobs = []
    for tid, turns in parsed.items():
        for it in range(n):
            for t in turns:
                if t.role == "felicity":
                    jobs.append(("turn", tid, it, t.index, ledger.SYSTEM, ledger.turn_prompt(turns, t.index), ledger.TURN_SCHEMA))
            jobs.append(("thread", tid, it, None, ledger.SYSTEM, ledger.thread_prompt(turns), ledger.THREAD_SCHEMA))
            jobs.append(("judge", tid, it, None, judge.SYSTEM, judge.prompt(turns), judge.SCHEMA))

    print(f"{len(jobs)} Claude calls ({n} iterations) -> {run_dir}")
    answers: dict = {}
    failures = []
    started = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {}
        for kind, tid, it, turn, system, prompt, schema in jobs:
            name = f"{kind}_{tid}_{'T' + str(turn) + '_' if turn is not None else ''}it{it}.json"
            futs[pool.submit(call, system=system, prompt=prompt, schema=schema, raw_path=raw / name)] = (kind, tid, it, turn)
        for i, fut in enumerate(as_completed(futs), 1):
            key = futs[fut]
            try:
                answers[key] = fut.result()
            except Exception as exc:  # noqa: BLE001 - a failed call is recorded, not fatal
                failures.append({"call": list(key), "error": str(exc)})
            if i % 20 == 0 or i == len(futs):
                print(f"  {i}/{len(futs)} done ({time.time() - started:.0f}s)")

    results, variant_results = {}, {}
    for tid, turns in parsed.items():
        per_it = []
        for it in range(n):
            led = {t.index: answers.get(("turn", tid, it, t.index)) for t in turns if t.role == "felicity"}
            thread = answers.get(("thread", tid, it, None))
            jud = answers.get(("judge", tid, it, None))
            if thread is None or jud is None or any(v is None for v in led.values()):
                continue  # an iteration with a failed call is dropped and reported
            per_it.append(rules.apply(turns, code[tid], led, thread, jud))
        combined = verdict.combine(per_it)
        target = variant_results if tid in variants else results
        target[tid] = {
            "turns": [t.to_dict() for t in turns],
            "iterations_used": len(per_it),
            "checks": combined,
            "verdict": verdict.transcript_verdict(combined, rubric),
            "axes": verdict.axis_summary(combined, rubric),
            "ledger": {str(t.index): [answers.get(("turn", tid, it, t.index)) for it in range(n)] for t in turns if t.role == "felicity"},
            "thread_read": [answers.get(("thread", tid, it, None)) for it in range(n)],
        }

    cost = 0.0
    for f in raw.glob("*.json"):
        d = json.loads(f.read_text())
        cost += d.get("cost_usd") or 0.0
    out = {
        "run_id": run_dir.name,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": MODEL,
        "iterations": n,
        "claude_calls": len(jobs),
        "failed_calls": failures,
        "cost_usd": round(cost, 2),
        "rubric": rubric,
        "golden": golden,
        "results": results,
        "grader": verdict.grade_grader(results, golden, rubric),
        "variants": {vid: {**variant_results[vid], "expected": v["expected"], "expected_decided_by": v["decided_by"], "tests": v["tests"],
                           "text": v["text"],
                           "match": variant_results[vid]["verdict"]["verdict"] == v["expected"]
                                    and (not v["decided_by"] or v["decided_by"] in variant_results[vid]["verdict"]["decided_by"])}
                     for vid, v in variants.items()},
    }
    (run_dir / "results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    g = out["grader"]
    print(f"\nverdicts: " + "  ".join(f"{tid}={r['verdict']['verdict']}" for tid, r in results.items()))
    vm = sum(1 for v in out["variants"].values() if v["match"])
    print("variants: " + "  ".join(f"{vid}={v['verdict']['verdict']}(exp {v['expected']})" for vid, v in out["variants"].items()) + f"  -> {vm}/{len(variants)} as expected")
    print(f"agreement with golden labels: {g['agree']}/{g['cells']} checks ({g['agreement']:.0%}); verdicts {g['verdict_agreement']}; "
          f"critical false passes: {len(g['critical_false_passes'])}; failed calls: {len(failures)}; cost ${out['cost_usd']}")

    from report import build
    build(run_dir)


if __name__ == "__main__":
    main()
