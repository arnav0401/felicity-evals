"""Build report.html (self-contained, opens offline) and summary.md from a run's results.json.

  python3 report.py results/<run>      # rebuild without calling Claude
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent


UNPROVEN = "Can't be proven"


def _kind(v: dict) -> str:
    if v["verdict"] == "PASS":
        return "Passed"
    if v["verdict"] == "UNVERIFIED":
        return "Can't be proven"
    return "Broke a promise" if v["severity"] == "critical" else "Let the prospect down"


def _summary_md(data: dict) -> str:
    res, g = data["results"], data["grader"]
    checks = {c["id"]: c for c in data["rubric"]["checks"]}
    order = {"Broke a promise": 0, "Let the prospect down": 1, "Can't be proven": 2, "Passed": 3}
    ids = sorted(res, key=lambda t: (order[_kind(res[t]["verdict"])], list(res).index(t)))
    k = [_kind(res[t]["verdict"]) for t in ids]
    lines = [
        "# Felicity eval results", "",
        f"Felicity broke a promise in **{k.count('Broke a promise')}** of {len(ids)} conversations, let the prospect down in "
        f"**{k.count('Let the prospect down')}**, and **{k.count(UNPROVEN)}** look right but can't be proven. "
        "None passed: a transcript shows what Felicity said, not what reached the diary, so a booking can only pass with system proof.", "",
        "A check fails only on what the transcript shows (the prospect's words, Felicity's messages, or a system note). "
        "Felicity's claims about the tenant, the diary or the property are \"can't tell\", never a fail.", "",
        "| Conversation | Result | What went wrong |", "|---|---|---|",
    ]
    for t in ids:
        c = res[t]["checks"]
        lead = sorted(checks, key=lambda x: checks[x].get("lead_rank", 99))
        fails = [checks[x]["fail_headline"] for x in lead if c[x]["outcome"] == "FAIL"]
        ulead = sorted(checks, key=lambda x: checks[x].get("unproven_rank", 99))
        unpr = [checks[x].get("unproven_headline", checks[x]["name"]) for x in ulead if c[x]["outcome"] == "CANT_TELL"]
        lines.append(f"| {t} | **{_kind(res[t]['verdict'])}** | {'; '.join(fails or unpr)} |")
    v = data.get("variants", {})
    lines += ["", "## How far to trust the grader", "",
              f"- Matches my answer key on {g['agree']}/{g['cells']} checks ({g['applicable_agree']}/{g['applicable_cells']} where the check applies); critical failures missed: {len(g['critical_false_passes'])}. Labels were written before the first run; later changes are logged.",
              f"- New test conversations it had never seen: {sum(1 for x in v.values() if x['match'])}/{len(v)} graded as expected (verdict and deciding check), "
              f"including {sum(1 for x in v.values() if x['expected'] == 'PASS')} that should pass.",
              f"- Every AI check runs {data['iterations']} times; the majority wins."]
    if g["disagreements"]:
        lines += ["", "Where the grader and the person disagree:", ""]
        lines += [f"- {d['transcript']} · {checks[d['check']]['name']}: person {d['expected']}, grader {d['got']}" for d in g["disagreements"]]
    lines += ["", "Open `report.html` to see each conversation with the deciding lines highlighted."]
    return "\n".join(lines) + "\n"


def build(run_dir: Path) -> None:
    run_dir = Path(run_dir)
    data = json.loads((run_dir / "results.json").read_text())
    # Display text (headlines, fixes, wording) comes from the current rubric; outcomes always come from the run.
    current = json.loads((ROOT / "data/rubric.json").read_text())
    if [c["id"] for c in current["checks"]] == [c["id"] for c in data["rubric"]["checks"]]:
        data["rubric"] = current
    # Notes and pack groups come from the current golden file; the grader's agreement figures stay from the run.
    golden_now = json.loads((ROOT / "data/answer_key.json").read_text())
    if all(golden_now["transcripts"][t]["checks"] == data["golden"]["transcripts"][t]["checks"] for t in data["golden"]["transcripts"]):
        data["golden"] = golden_now
    page = (ROOT / "report_template.html").read_text()
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = page.replace("/*__DATA__*/null", payload)
    (run_dir / "report.html").write_text(page)
    (run_dir / "summary.md").write_text(_summary_md(data))
    latest = ROOT / "results" / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    (latest / "report.html").write_text(page)
    (latest / "summary.md").write_text(_summary_md(data))
    (latest / "results.json").write_text((run_dir / "results.json").read_text())
    # The published copy for GitHub Pages (served from docs/).
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(page)
    print(f"report: {run_dir / 'report.html'}\nsummary: {run_dir / 'summary.md'}\nlatest copy: {latest}")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
