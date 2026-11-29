# Felicity eval suite

Grades the nine Felicity transcripts against the guarantees from Task 1, and shows the results in a page anyone can read.

**Start here:** the live report is at **https://arnav0401.github.io/felicity-evals/** (the same page as `results/latest/report.html`). The design, assumptions and the note on running it in practice are in `docs/Felicity - Eval Suite - One Pager.pdf`.

## The result

Felicity broke a promise in 4 of 9 conversations (P2, F1, F2, F3), let the prospect down in 3 (D1, D2, N1), and 2 look right but can't be proven (P1, P3). None passed. A transcript shows what Felicity said, not what reached the diary, so a booking passes only with system proof. One of six extra test conversations includes a system note proving its booking, and the suite passes it.

How far to trust it:
- 115/117 checks match my hand labels (62/64 where the check applies). The labels were written before the first run; every later change is logged with its reason.
- 0 critical failures were missed.
- 6/6 new, unseen conversations were graded as expected, by the expected check.
- Every LLM check runs 5 times, and the majority wins.

## Run it

| Command | What it does |
|---|---|
| `python3 run.py` | Grades the 9 transcripts and the 6 test conversations, 5 runs each. Uses the Claude Code CLI with your normal login, so no API key is needed. About 2 minutes and $1.40. |
| `python3 report.py results/<run>` | Rebuilds the report from the saved answers, with no LLM calls |
| `python3 -m unittest discover tests` | Tests the code checks |

It uses only the Python standard library.

## What's where

| Path | Contents |
|---|---|
| `data/transcripts.json` | The pack's nine transcripts, unchanged |
| `data/variants.json` | Six new test conversations, with the expected results set before running |
| `data/rubric.json` | The 13 checks: question, pass rule, severity, method and why each one matters |
| `data/golden.json` | My hand labels, plus a log of every change and its reason |
| `evals/checks.py` | Deterministic checks: no reply, repeated messages, system notes, house numbers |
| `evals/ledger.py` + `evals/rules.py` | LLM extracts facts, rules decide: Claude fills a fixed JSON schema per message (from the conversation up to that point); plain-code rules apply the guarantees |
| `evals/judge.py` | LLM-as-a-judge, only for the three subjective checks |
| `evals/verdict.py` | One ordered verdict rule, the 5-run majority, and agreement with my labels |
| `results/<run>/` | `raw/` (every LLM call), `results.json`, `report.html`, `summary.md` |
