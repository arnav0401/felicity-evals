# Felicity eval suite

Grades the nine Felicity transcripts against the Task 1 guarantees, and shows the results on one page.

**Live report:** https://arnav0401.github.io/felicity-evals/

## Result

Broke a promise in 4 (P2, F1, F2, F3) · let the prospect down in 3 (D1, D2, N1) · can't be proven in 2 (P1, P3) · passed 0.

The grader matches my answer key on 115/117 checks, misses no broken promise, and grades 6/6 new test conversations as expected.

## How it works

1. **Parse** each transcript into numbered turns: who said what, in order. `evals/parse.py`
2. **Code checks** what the words alone settle: system notes, house numbers, replies sent, repeated messages. `evals/checks.py`
3. **Claude reads** each Felicity message, seeing only the conversation up to it, and fills a fixed JSON schema with exact quotes. `evals/ledger.py`
   An **LLM judge** grades only the three subjective checks: pressure, owning mistakes, a reason with an alternative. `evals/judge.py`
   Every call runs 5 times, through `evals/llm.py`.
4. **Rules decide**: code checks each quote is really in the transcript, then applies the guarantees. 13 checks per conversation. `evals/rules.py`
5. **Verdict**: the majority of the 5 runs, then one ranked result per conversation: broke a promise, let the prospect down, can't be proven, or passed. `evals/verdict.py`
6. **Report**: `report.py` builds the page from `results.json`.

A check fails only on what the transcript shows. Claims about the diary, the tenant or the property need system records, so they are "can't tell".

## Run it

Needs Python 3 and the Claude Code CLI, logged in. No API key and no other packages.

| Command | What it does |
|---|---|
| `python3 run.py` | Full run: 15 conversations × 5 runs, 295 Claude calls, about 2 minutes |
| `python3 run.py --run results/<id>` | Re-run, reusing saved Claude answers (no new calls) |
| `python3 report.py results/<id>` | Rebuild the report only |
| `python3 -m unittest discover tests` | Test the code checks and quote verification |

## Files

| Path | What it is |
|---|---|
| `data/transcripts.json` | The nine transcripts, unchanged |
| `data/rubric.json` | The 13 checks and the report's wording |
| `data/answer_key.json` | My expected result for every check, used to test the grader; changes are logged with reasons |
| `data/variants.json` | Six conversations I wrote in new wording, to test the grader isn't tuned to the nine |
| `results/latest/` | The newest report, summary and `results.json` |
| `results/<run>/raw/` | Every Claude call and answer, for auditing |
