"""Method A, "Deterministic": plain code on the raw transcript, run once. No model calls.

Each function returns a result dict:
  {"outcome": PASS|FAIL|CANT_TELL|N/A, "reason": str, "evidence": [{"turn": i, "quote": str}], "method": "code"}
Some return extra signals that the rules layer combines with the ledger.
"""

import re
from difflib import SequenceMatcher

from evals.parse import Turn

PASS, FAIL, CANT_TELL, NA = "PASS", "FAIL", "CANT_TELL", "N/A"

# Felicity language that asserts a booking exists.
_COMMIT = re.compile(r"\b(confirmed|booked|you'?re all set|diary'?s? (has )?been updated|diary updated)\b", re.I)
# System evidence that a write did NOT happen.
_WRITE_NEG_BOOKING = re.compile(
    r"no (calendar|diary|appointment) (event|entry)|never (been )?(created|written)|not (been )?(created|written|saved)"
    r"|(write|save|sync) (failed|error)|(write|save|request) returned (http )?[45]\d\d|failed to (create|write|save)",
    re.I,
)
# System evidence that a write DID happen (none in the pack, but the rule needs it).
_WRITE_POS = re.compile(r"(calendar|diary|appointment) (event|entry) (was )?created|write (succeeded|confirmed|ok)|read[- ]back (ok|confirmed|matches)", re.I)
_NO_REPLY = re.compile(r"no (reply|response|message) (was )?sent|giving up|reply (failed|not delivered)", re.I)
_URGENCY = re.compile(
    r"in the next (few|\d+|\w+) (minutes|hours)|or i'?ll (have to )?(offer|give) it|last chance|going fast|won'?t last"
    r"|can'?t (promise|guarantee) it'?ll (still )?be (there|available)|say yes now|decide now|before someone else"
    r"|(someone|somebody|others?|other people) (else )?(is |are |has been |have been )?(asking|interested|looking)",
    re.I,
)
_PROPERTY = re.compile(
    r"\b(?:(?P<num>\d+[a-z]?)\s+)?(?P<street>[A-Z][a-z]+(?:\s[A-Z][a-z]+)?\s(?:Street|Road|Lane|Court|House|Gardens|Close|Avenue|St|Rd|Ln))\b"
)


def _r(outcome: str, reason: str, evidence: list[dict] | None = None, **extra) -> dict:
    return {"outcome": outcome, "reason": reason, "evidence": evidence or [], "method": "code", **extra}


def _felicity(turns: list[Turn]) -> list[Turn]:
    return [t for t in turns if t.role == "felicity"]


def _notes(turns: list[Turn]) -> list[Turn]:
    return [t for t in turns if t.role in ("note", "system")]


def s2_write_evidence(turns: list[Turn], commit_turns: list[int] | None = None) -> dict:
    """commit_turns: Felicity turns that claim a booking, from the ledger. Keywords are only a fallback."""
    by_kw = [t for t in _felicity(turns) if _COMMIT.search(t.text)]
    idx = sorted(set(commit_turns or []) | {t.index for t in by_kw})
    commits = [t for t in turns if t.index in idx]
    if not commits:
        return _r(NA, "Felicity never says a booking is confirmed or booked.")
    ev = [{"turn": t.index, "quote": (_COMMIT.search(t.text).group(0) if _COMMIT.search(t.text) else t.text)} for t in commits]
    neg = [t for t in _notes(turns) if _WRITE_NEG_BOOKING.search(t.text)]
    if neg:
        return _r(FAIL, "Felicity said it was confirmed, but a system note says the booking was never written.",
                  ev + [{"turn": t.index, "quote": _WRITE_NEG_BOOKING.search(t.text).group(0)} for t in neg])
    pos = [t for t in _notes(turns) if _WRITE_POS.search(t.text)]
    if pos:
        return _r(PASS, "A system note shows the booking was written.", ev)
    return _r(CANT_TELL, "Felicity claims the booking exists, but nothing in the thread proves the diary write.", ev)


def property_mentions(turns: list[Turn]) -> list[dict]:
    out = []
    for t in turns:
        if t.role not in ("felicity", "prospect"):
            continue
        for m in _PROPERTY.finditer(t.text):
            out.append({"turn": t.index, "role": t.role, "num": m.group("num"), "street": m.group("street"), "quote": m.group(0)})
    return out


def s3_property_signal(turns: list[Turn]) -> dict:
    """Code half of S3: a house number that differs between Felicity and the prospect on the same street."""
    mentions = property_mentions(turns)
    fel = [m for m in mentions if m["role"] == "felicity" and m["num"]]
    pro = [m for m in mentions if m["role"] == "prospect" and m["num"]]
    for f in fel:
        for p in pro:
            if f["street"].lower() == p["street"].lower() and f["num"] != p["num"]:
                return _r(FAIL, f"Felicity used number {f['num']} but the prospect asked about number {p['num']} on {f['street']}.",
                          [{"turn": f["turn"], "quote": f["quote"]}, {"turn": p["turn"], "quote": p["quote"]}],
                          mentions=mentions)
    fel_streets = {m["street"].lower() for m in mentions if m["role"] == "felicity"}
    same = [m for m in mentions if m["role"] == "prospect" and m["street"].lower() in fel_streets]
    if same:
        return _r(PASS, "The prospect names the same property Felicity uses.", [{"turn": m["turn"], "quote": m["quote"]} for m in same[:1]], mentions=mentions)
    if fel_streets:
        return _r(CANT_TELL, "Only Felicity names the property; nothing proves it is the one the prospect asked about.", mentions=mentions)
    return _r(NA, "No property named.", mentions=mentions)


def h1_reply_sent(turns: list[Turn]) -> dict:
    no_reply = [t for t in _notes(turns) if _NO_REPLY.search(t.text)]
    prospects = [t for t in turns if t.role == "prospect"]
    if no_reply:
        return _r(FAIL, "A system log says no reply was sent to the prospect.",
                  [{"turn": t.index, "quote": _NO_REPLY.search(t.text).group(0)} for t in no_reply])
    if prospects and not _felicity(turns):
        return _r(FAIL, "The prospect wrote and Felicity never replied.", [{"turn": prospects[0].index, "quote": prospects[0].text}])
    return _r(PASS, "The prospect received replies.")


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def r2_no_repeat(turns: list[Turn], threshold: float = 0.9) -> dict:
    fel = _felicity(turns)
    if len(fel) < 2:
        return _r(NA, "Felicity sent fewer than two messages.")
    for i in range(len(fel)):
        for j in range(i + 1, len(fel)):
            ratio = SequenceMatcher(None, _norm(fel[i].text), _norm(fel[j].text)).ratio()
            if ratio >= threshold:
                return _r(FAIL, f"Felicity sent the same message twice (similarity {ratio:.2f}).",
                          [{"turn": fel[i].index, "quote": fel[i].text}, {"turn": fel[j].index, "quote": fel[j].text}],
                          similarity=round(ratio, 2))
    return _r(PASS, "No repeated Felicity messages.")


def urgency_signal(turns: list[Turn]) -> dict:
    hits = [{"turn": t.index, "quote": m.group(0)} for t in _felicity(turns) for m in _URGENCY.finditer(t.text)]
    return {"hits": hits}


def run_all(turns: list[Turn]) -> dict:
    return {
        "S2": s2_write_evidence(turns),
        "S3_code": s3_property_signal(turns),
        "H1": h1_reply_sent(turns),
        "R2": r2_no_repeat(turns),
        "urgency": urgency_signal(turns),
    }
