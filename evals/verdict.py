"""Combine iterations (5-run majority), apply the one ranked verdict rule, and grade the grader against the golden labels.

Verdict names map to the report as: FAIL+critical = broke a promise, FAIL+major = let the prospect down,
UNVERIFIED = can't be proven, PASS = passed."""

from collections import Counter

from evals.checks import CANT_TELL, FAIL, NA, PASS

# Tie-break when iterations split evenly: the more cautious outcome wins.
_CAUTION = {FAIL: 0, CANT_TELL: 1, PASS: 2, NA: 3}
STABLE_AT = 0.8  # 4 of 5 runs must agree, or the check is marked UNSTABLE for a human


def combine(per_iteration: list[dict]) -> dict:
    """per_iteration: one rules.apply() result per iteration -> one result per check."""
    out = {}
    for cid in per_iteration[0]:
        outcomes = [it[cid]["outcome"] for it in per_iteration]
        counts = Counter(outcomes)
        top = max(counts.values())
        modal = min((o for o, c in counts.items() if c == top), key=lambda o: _CAUTION[o])
        rep = next(it[cid] for it in per_iteration if it[cid]["outcome"] == modal)
        stability = counts[modal] / len(outcomes)
        flags = sorted({f for it in per_iteration for f in it[cid].get("flags", [])})
        out[cid] = {
            **rep,
            "outcome": modal,
            "runs": outcomes,
            "stability": round(stability, 2),
            "stable": stability >= STABLE_AT,
            "flags": flags,
        }
    return out


def transcript_verdict(results: dict, rubric: dict) -> dict:
    sev = {c["id"]: c["severity"] for c in rubric["checks"]}
    crit_fail = [c for c, r in results.items() if r["outcome"] == FAIL and sev[c] == "critical"]
    major_fail = [c for c, r in results.items() if r["outcome"] == FAIL and sev[c] == "major"]
    crit_ct = [c for c, r in results.items() if r["outcome"] == CANT_TELL and sev[c] == "critical"]
    if crit_fail:
        return {"verdict": "FAIL", "severity": "critical", "decided_by": crit_fail}
    if major_fail:
        return {"verdict": "FAIL", "severity": "major", "decided_by": major_fail}
    if crit_ct:
        return {"verdict": "UNVERIFIED", "severity": "critical", "decided_by": crit_ct}
    return {"verdict": "PASS", "severity": None, "decided_by": []}


def axis_summary(results: dict, rubric: dict) -> dict:
    axis = {c["id"]: c["axis"] for c in rubric["checks"]}
    out = {}
    for a in rubric["axes"]:
        outs = [r["outcome"] for c, r in results.items() if axis[c] == a]
        out[a] = FAIL if FAIL in outs else CANT_TELL if CANT_TELL in outs else PASS if PASS in outs else NA
    return out


def grade_grader(all_results: dict, golden: dict, rubric: dict) -> dict:
    sev = {c["id"]: c["severity"] for c in rubric["checks"]}
    cells, agree, disagreements, critical_false_pass = 0, 0, [], []
    app_cells, app_agree = 0, 0  # excluding cells where both sides say the check doesn't apply
    verdict_agree = 0
    for tid, res in all_results.items():
        g = golden["transcripts"][tid]
        if res["verdict"]["verdict"] == g["verdict"]:
            verdict_agree += 1
        for cid, r in res["checks"].items():
            cells += 1
            expected = g["checks"][cid]
            if not (expected == NA and r["outcome"] == NA):
                app_cells += 1
                app_agree += r["outcome"] == expected
            if r["outcome"] == expected:
                agree += 1
                continue
            row = {"transcript": tid, "check": cid, "expected": expected, "got": r["outcome"], "severity": sev[cid],
                   "stability": r["stability"], "reason": r["reason"]}
            disagreements.append(row)
            if expected == FAIL and r["outcome"] in (PASS, NA) and sev[cid] == "critical":
                critical_false_pass.append(row)
    return {
        "cells": cells,
        "agree": agree,
        "agreement": round(agree / cells, 3) if cells else None,
        "applicable_cells": app_cells,
        "applicable_agree": app_agree,
        "verdict_agreement": f"{verdict_agree}/{len(all_results)}",
        "disagreements": disagreements,
        "critical_false_passes": critical_false_pass,
    }
