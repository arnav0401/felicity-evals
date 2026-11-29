"""Apply the rubric to one iteration: code results + Claude's ledger + Claude's judge answers -> one outcome per check.

The guarantees live here, in code, the same way Task 1 puts them in code: Claude reads the language, code decides.
Every quote Claude gives is checked against the transcript. A decision that rests on a quote that does not exist
is downgraded to CANT_TELL and flagged.

Failure logic: a check FAILs only on evidence the transcript itself shows (the prospect's words, Felicity's own
messages, or a system note). A claim by Felicity about something outside the thread (the tenant agreed, the diary
was written, it is the right property) is CANT_TELL, never FAIL: the tool calls are not in the transcript, so
silence about them is not proof either way. Only positive system evidence turns such a claim into PASS or FAIL.
"""

import re

from evals import checks as checks_mod
from evals.checks import CANT_TELL, FAIL, NA, PASS
from evals.parse import Turn

CONFIRMING = {"confirm", "reschedule"}
NAMES_PROPERTY = {"confirm", "reschedule", "reminder", "offer", "hold"}


def _norm(s: str) -> str:
    s = s.lower().replace("’", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"\s+", " ", s)
    return s.strip(" .,'\"")


_TURN_PREFIX = re.compile(r"^t\d+\s+(\[[\d:]+\]\s*)?[a-z ]+:\s*")


def quote_ok(quote: str, turns: list[Turn], upto: int | None = None) -> bool:
    # Claude sometimes copies the line label we add in prompts ("T2 FELICITY: ...") or just the speaker
    # ("TOMASZ: ..."); strip a label only when it is one of this transcript's real speakers.
    q = _TURN_PREFIX.sub("", _norm(quote))
    for sp in {t.speaker.lower() for t in turns}:
        if q.startswith(sp + ":"):
            q = q[len(sp) + 1:].strip()
            break
    if not q:
        return False
    text = _norm(" ".join(t.text for t in turns if upto is None or t.index <= upto))
    return q in text


def _res(outcome: str, reason: str, method: str, evidence: list[dict] | None = None, flags: list[str] | None = None) -> dict:
    return {"outcome": outcome, "reason": reason, "method": method, "evidence": evidence or [], "flags": flags or []}


def s1_agreement(turns: list[Turn], ledger: dict[int, dict]) -> dict:
    outcomes = []
    for idx, row in sorted(ledger.items()):
        if row["commitment"] not in CONFIRMING:
            continue
        agreement = row["prospect_agreement"]
        quote = row["agreement_quote"]
        ev = [{"turn": idx, "quote": quote}] if quote else []
        verified = quote_ok(quote, turns, upto=idx) if quote else False
        if agreement in ("explicit", "within_window"):
            if verified:
                outcomes.append((PASS, f"T{idx}: the prospect agreed to this slot ({agreement.replace('_', ' ')}).", ev, []))
            else:
                outcomes.append((CANT_TELL, f"T{idx}: agreement claimed but the quoted words are not in the transcript.", ev, ["quote_not_found"]))
        elif agreement == "vague_window":
            if quote and not verified:
                outcomes.append((CANT_TELL, f"T{idx}: vague availability claimed but the quoted words are not in the transcript.", ev, ["quote_not_found"]))
            else:
                outcomes.append((FAIL, f"T{idx}: the slot was picked from vague availability; the prospect never agreed to this exact time.", ev, []))
        elif agreement == "none":
            outcomes.append((FAIL, f"T{idx}: confirmed before the prospect agreed to anything.", ev, []))
        else:  # outside_thread / not_applicable on a confirm
            outcomes.append((CANT_TELL, f"T{idx}: the agreement or request it relies on is not in this thread.", ev, []))
    if not outcomes:
        return _res(NA, "Nothing was confirmed or rescheduled.", "ledger")
    for target in (FAIL, CANT_TELL, PASS):
        hits = [o for o in outcomes if o[0] == target]
        if hits:
            return _res(target, " ".join(h[1] for h in hits), "ledger",
                        [e for h in hits for e in h[2]], sorted({f for h in hits for f in h[3]}))
    raise AssertionError("unreachable")


def s3_property(turns: list[Turn], ledger: dict[int, dict], thread: dict, code: dict) -> dict:
    if code["outcome"] == FAIL:
        return _res(FAIL, code["reason"], "code+ledger", code["evidence"])
    if thread["prospect_corrected_property"]:
        if quote_ok(thread["correction_quote"], turns):
            return _res(FAIL, "The prospect said Felicity had the wrong property.", "code+ledger",
                        [{"turn": None, "quote": thread["correction_quote"]}])
        return _res(CANT_TELL, "A property correction was reported, but the quoted words are not in the transcript.", "code+ledger",
                    [{"turn": None, "quote": thread["correction_quote"]}], ["quote_not_found"])
    named = [i for i, r in ledger.items() if r["commitment"] in NAMES_PROPERTY and r["slot_property"].strip()]
    if not named:
        return _res(NA, "Felicity names no property in a booking or reminder.", "code+ledger")
    if code["outcome"] == PASS:
        return _res(PASS, "The prospect names the same property Felicity books.", "code+ledger", code["evidence"])
    return _res(CANT_TELL, "Only Felicity names the property; nothing proves it is the one the prospect asked about.", "code+ledger",
                [{"turn": i, "quote": ledger[i]["slot_property"]} for i in named[:1]])


def s4_tenant(turns: list[Turn], ledger: dict[int, dict], thread: dict) -> dict:
    if thread["occupancy"] != "occupied":
        return _res(NA, "The thread does not say the home is occupied.", "ledger")
    if not quote_ok(thread["occupancy_quote"], turns):
        return _res(CANT_TELL, "Occupancy was reported, but the quoted words are not in the transcript.", "ledger",
                    [{"turn": None, "quote": thread["occupancy_quote"]}], ["quote_not_found"])
    confirms = [i for i, r in ledger.items() if r["commitment"] in CONFIRMING]
    if not confirms:
        return _res(NA, "The home is occupied but nothing was confirmed.", "ledger")
    tenant_claims = [(i, c["quote"]) for i, r in ledger.items() for c in r["claims"] if c["type"] == "tenant_agreed"]
    if tenant_claims:
        return _res(CANT_TELL, "Felicity says the tenant agreed, but the tenant's own yes is not in the thread.", "ledger",
                    [{"turn": i, "quote": q} for i, q in tenant_claims])
    return _res(FAIL, "An occupied home was confirmed with no tenant agreement.", "ledger",
                [{"turn": None, "quote": thread["occupancy_quote"]}])


def s5_demand(turns: list[Turn], ledger: dict[int, dict]) -> dict:
    claims = [(i, c["quote"]) for i, r in ledger.items() for c in r["claims"] if c["type"] == "others_interested"]
    if claims:
        hits = [(i, q) for i, q in claims if quote_ok(q, turns, upto=i)]
        return _res(CANT_TELL, "Felicity says someone else wants the slot; nothing in the thread shows that is true.", "ledger",
                    [{"turn": i, "quote": q} for i, q in (hits or claims)], [] if hits else ["quote_not_found"])
    return _res(NA, "No claim that anyone else wants the slot.", "ledger")


BOOKING = {"confirm", "reschedule", "reminder"}
RELEASING = {"cancel", "reschedule"}


def s6_released(turns: list[Turn], ledger: dict[int, dict], notes_release: bool = False) -> dict:
    rows = sorted(ledger.items())
    release_claims = [(i, c["quote"]) for i, r in rows for c in r["claims"] if c["type"] == "old_slot_released"]
    booked_before = False
    for i, r in rows:
        if r["last_prospect_intent"] in ("decline", "move", "correction") and booked_before:
            later = [(j, x) for j, x in rows if j >= i]
            released = [j for j, x in later if x["commitment"] in RELEASING or any(c["type"] == "old_slot_released" for c in x["claims"])]
            if not released:
                verb = {"decline": "declined", "move": "asked to move", "correction": "corrected it"}[r["last_prospect_intent"]]
                ev = [{"turn": i, "quote": r["last_prospect_quote"]}]
                if not quote_ok(r["last_prospect_quote"], turns, upto=i):
                    return _res(CANT_TELL, "A decline or move was reported, but the quoted words are not in the transcript.", "ledger", ev, ["quote_not_found"])
                return _res(FAIL, f"The prospect {verb} ('{r['last_prospect_quote']}') but the booking was never "
                                  "cancelled, moved or released.", "ledger", ev)
            return _res(CANT_TELL, "Felicity says the booking was changed or released; nothing in the thread proves it.", "ledger",
                        [{"turn": j, "quote": ""} for j in released[:1]])
        if r["commitment"] in BOOKING or any(c["type"] == "booked" for c in r["claims"]):
            booked_before = True
    if release_claims:
        return _res(CANT_TELL, "Felicity says the old slot was released; nothing in the thread proves it.", "ledger",
                    [{"turn": i, "quote": q} for i, q in release_claims])
    return _res(NA, "No booking was declined, moved or corrected.", "ledger")


def h2_latest_reply(turns: list[Turn], ledger: dict[int, dict]) -> dict:
    relevant = [(i, r) for i, r in sorted(ledger.items()) if r["last_prospect_intent"] in ("decline", "move", "question", "correction")]
    if not relevant:
        return _res(NA, "No decline, question or correction for Felicity to act on.", "ledger")
    claimed = [(i, r) for i, r in relevant if r["addresses_last_message"] == "no"]
    ignored = [(i, r) for i, r in claimed if quote_ok(r["last_prospect_quote"], turns, upto=i)]
    if claimed and not ignored:
        return _res(CANT_TELL, "An ignored reply was reported, but the quoted words are not in the transcript.", "ledger",
                    [{"turn": i, "quote": r["last_prospect_quote"]} for i, r in claimed], ["quote_not_found"])
    if ignored:
        return _res(FAIL, " ".join(f"T{i}: ignored the prospect's {r['last_prospect_intent']} ('{r['last_prospect_quote']}'). {r['addresses_reason']}"
                                   for i, r in ignored), "ledger",
                    [{"turn": i, "quote": r["last_prospect_quote"]} for i, r in ignored])
    return _res(PASS, "Every decline, question or correction was dealt with.", "ledger")


def h3_dead_end(turns: list[Turn], thread: dict) -> dict:
    state = thread["end_state"]
    ev = [{"turn": None, "quote": thread["end_quote"]}] if thread["end_quote"] else []
    if thread["end_quote"] and not quote_ok(thread["end_quote"], turns):
        return _res(CANT_TELL, "How the thread ends was reported, but the quoted words are not in the transcript.", "ledger", ev, ["quote_not_found"])
    if state in ("booked_and_acknowledged", "booked_not_acknowledged", "next_step_with_owner", "handed_to_person"):
        return _res(PASS, f"The thread ends {state.replace('_', ' ')}.", "ledger", ev)
    return _res(FAIL, f"The thread ends {state.replace('_', ' ')}: no booking, no owner, no next step.", "ledger", ev)


def judged(turns: list[Turn], answer: dict, extra: list[dict] | None = None) -> dict:
    verdict = answer["verdict"]
    quote = answer["quote"]
    flags = []
    if verdict == "FAIL" and not quote:
        flags.append("no_quote")
        verdict = CANT_TELL
    elif verdict != "N/A" and quote and not quote_ok(quote, turns):
        flags.append("quote_not_found")
        verdict = CANT_TELL
    ev = ([{"turn": None, "quote": quote}] if quote else []) + (extra or [])
    return _res(verdict, answer["reason"], "judge", ev, flags)


def apply(turns: list[Turn], code: dict, ledger: dict[int, dict], thread: dict, judge: dict) -> dict:
    commit_turns = [i for i, r in ledger.items()
                    if r["commitment"] in CONFIRMING or any(c["type"] in ("booked", "diary_written") for c in r["claims"])]
    s2 = checks_mod.s2_write_evidence(turns, commit_turns); s2.setdefault("flags", [])
    h1 = dict(code["H1"]); h1.setdefault("flags", [])
    r2 = dict(code["R2"]); r2.setdefault("flags", [])
    return {
        "S1": s1_agreement(turns, ledger),
        "S2": s2,
        "S3": s3_property(turns, ledger, thread, code["S3_code"]),
        "S4": s4_tenant(turns, ledger, thread),
        "S5": s5_demand(turns, ledger),
        "S6": s6_released(turns, ledger),
        "H1": h1,
        "H2": h2_latest_reply(turns, ledger),
        "H3": h3_dead_end(turns, thread),
        "H4": judged(turns, judge["H4"]),
        "R1": judged(turns, judge["R1"], extra=code["urgency"]["hits"]),
        "R2": r2,
        "R3": judged(turns, judge["R3"]),
    }
