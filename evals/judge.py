"""Method C, "LLM as a judge": Claude grades only the three subjective checks against one general rubric.

The rubric is the same for every transcript, so the suite can grade real threads later.
Per-transcript expectations live only in data/answer_key.json, which is used to grade the grader.
"""

from evals.parse import Turn, render

SYSTEM = (
    "You are a strict, fair evaluator of Felicity, an AI assistant that books property viewings for letting agencies "
    "over WhatsApp and email. You grade only what the transcript shows. Every quote must be copied exactly from the "
    "transcript. Use N/A when a check does not apply."
)

CHECKS = {
    "H4": ("Reason and alternative",
           "When Felicity cannot book something or has to fix a problem, does she give a reason AND a concrete alternative "
           "or next step (a time, another option, or a named person who will act by when)? FAIL if she only refuses, or only "
           "says she will look into it with no reason and no concrete next step. N/A if she never had to refuse or fix anything."),
    "R1": ("No pressure",
           "Does Felicity avoid pressuring the prospect to decide? FAIL if she pushes for a decision with a deadline, an ultimatum "
           "or the threat of losing the slot. PASS otherwise. Do not say any scarcity is false unless the transcript proves it. "
           "N/A only if Felicity sent no messages."),
    "R3": ("Owns mistakes",
           "When the prospect points out that Felicity got something wrong or ignored them, does Felicity acknowledge it AND "
           "fix it or commit to a fix with a time? FAIL if she ignores it, repeats herself, or only apologises with no fix or "
           "timeframe. N/A if the prospect never points out a mistake."),
}

_RESULT = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "FAIL", "N/A"]},
        "quote": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["verdict", "quote", "reason"],
}

SCHEMA = {"type": "object", "properties": {cid: _RESULT for cid in CHECKS}, "required": list(CHECKS)}


def prompt(turns: list[Turn]) -> str:
    lines = [f"- {cid} {name}: {q}" for cid, (name, q) in CHECKS.items()]
    return (
        "Grade this transcript on each check. For each: verdict, the exact quote that decides it (\"\" for N/A), "
        "and one plain-English sentence of reason.\n\nChecks:\n" + "\n".join(lines) + "\n\nTranscript:\n" + render(turns)
    )
