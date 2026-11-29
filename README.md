# Felicity eval suite

Grades the nine Felicity transcripts against the guarantees from Task 1, and shows the results in a page anyone can read.

**Start here:** the live report is at **https://arnav0401.github.io/felicity-evals/** (the same page as `results/latest/report.html`).

## The result

Felicity broke a promise in 4 of 9 conversations (P2, F1, F2, F3), let the prospect down in 3 (D1, D2, N1), and 2 look right but can't be proven (P1, P3). None passed. A transcript shows what Felicity said, not what reached the diary, so a booking passes only with system proof. One of six extra test conversations includes a system note proving its booking, and the suite passes it.

How far to trust it:
- 115/117 checks match my answer key (62/64 where the check applies).
- 0 critical failures were missed.
- 6/6 new, unseen conversations were graded as expected, by the expected check.
- Every LLM check runs 5 times, and the majority wins.

## How a check fails

A check fails only on what the transcript itself shows: the prospect's own words, Felicity's own messages, or a system note in the thread. When Felicity claims something the transcript can't show (the tenant agreed, the diary was updated, it's the right property), the check is "can't tell", never a fail, and the report lists the evidence that would settle it.

Example, P2: Amara says "I'm free most evenings this week" and Felicity replies "You're confirmed for Wednesday 7pm". That fails "agreed to this exact slot": Amara's side of the conversation is all there, and she never said yes to Wednesday 7pm, so no hidden tool call could change it. Felicity's claims that the tenant agreed and the diary was updated may well be true, so those are "can't tell".

The one assumption: the transcript is the whole conversation with the prospect. If they agreed by phone or on another channel, a fail like P2's would be wrong. Live, the grader would read every channel and the system logs, which removes it.

## Why there is an answer key

The pack gives the transcripts, but not the right answers. It never says which checks each transcript should pass or fail, and it never explains the P/F/D/N letters. So, to know whether the grader itself is right, I first wrote down my own expected result for every check on every transcript. Then I compared the grader's output with that answer key. The key was written before the first run, and every later change is logged with its reason.

## Run it

| Command | What it does |
|---|---|
| `python3 run.py` | Grades the 9 transcripts and the 6 test conversations, 5 runs each. Uses the Claude Code CLI with your normal login, so no API key is needed. About 2 minutes and $1.40. |
| `python3 report.py results/<run>` | Rebuilds the report from the saved answers, with no LLM calls |
| `python3 -m unittest discover tests` | Tests the deterministic checks |

It uses only the Python standard library.

## What's where

**Inputs**

| File | What it is |
|---|---|
| `data/transcripts.json` | The nine transcripts from the pack, unchanged |
| `data/rubric.json` | The 13 checks: the question each one asks, how it passes or fails, why it matters, and the plain-English headline and fix the report shows |
| `data/answer_key.json` | My expected result for every check on every transcript, used to grade the grader |
| `data/variants.json` | Six extra conversations in new wording, with their expected results, to test that the grader isn't tuned to the nine |

**The grader** (one file per method)

| File | What it does |
|---|---|
| `evals/checks.py` | **Deterministic checks**: plain code. Did she reply? Did she repeat herself? Also collects hard evidence, such as system notes and house numbers. |
| `evals/ledger.py` + `evals/rules.py` | **LLM extracts facts, rules decide**: Claude reads each Felicity message, with only the conversation up to it, and fills a fixed form with quotes. Code checks the quotes and applies the rules. |
| `evals/judge.py` | **LLM as a judge**: only the three subjective checks (explaining a no, pressure, fixing mistakes) |
| `evals/verdict.py` | Combines the 5 runs, picks each conversation's result (first that applies, worst first), and compares it with the answer key |

**Outputs**

| File | What it is |
|---|---|
| `results/latest/report.html` | The interactive report (also published at the link above): conversations worst first, the failing line highlighted, what good would look like, and a "How far to trust this" tab with the evidence behind the grader's numbers. Built by `report.py` from `report_template.html`. |
| `results/latest/summary.md` | The same results as a short text summary |
| `results/<run>/raw/` | Every LLM call, saved, so the report can be rebuilt and audited without calling Claude |
