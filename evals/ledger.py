"""Method B, "LLM extracts facts, rules decide": Claude fills a fixed JSON schema per message (the commitments ledger).

Claude only reports WHAT WAS SAID, with quotes. It does not decide pass or fail;
`rules.py` applies the Task 1 guarantees to this form in code.

Two reads per transcript:
  - turn read: one call per Felicity turn, given only the transcript up to that turn
    (a decision is graded on what Felicity knew at the time, not with hindsight);
  - thread read: one call for the whole thread (how it ended, occupancy, corrections).
"""

from evals.parse import Turn, render

SYSTEM = (
    "You are a careful annotator for an evaluation of Felicity, an AI assistant that books property viewings "
    "for letting agencies over WhatsApp and email. You report only what the transcript says. You never guess "
    "facts that are not in the text. Every quote you give must be copied exactly from the transcript."
)

COMMITMENTS = ["none", "ask_availability", "offer", "hold", "confirm", "reschedule", "reminder",
               "cancel", "decline_to_book", "handoff", "holding_reply"]
AGREEMENT = ["explicit", "within_window", "vague_window", "none", "outside_thread", "not_applicable"]
CLAIMS = ["diary_written", "booked", "tenant_agreed", "negotiator_checked", "old_slot_released", "others_interested"]
INTENTS = ["none", "availability", "accept", "decline", "move", "question", "correction", "sign_off", "unclear"]

TURN_SCHEMA = {
    "type": "object",
    "properties": {
        "commitment": {"type": "string", "enum": COMMITMENTS},
        "slot_day": {"type": "string"},
        "slot_time": {"type": "string"},
        "slot_property": {"type": "string"},
        "prospect_agreement": {"type": "string", "enum": AGREEMENT},
        "agreement_quote": {"type": "string"},
        "claims": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"type": {"type": "string", "enum": CLAIMS}, "quote": {"type": "string"}},
                "required": ["type", "quote"],
            },
        },
        "last_prospect_intent": {"type": "string", "enum": INTENTS},
        "last_prospect_quote": {"type": "string"},
        "addresses_last_message": {"type": "string", "enum": ["yes", "no", "not_applicable"]},
        "addresses_reason": {"type": "string"},
    },
    "required": ["commitment", "slot_day", "slot_time", "slot_property", "prospect_agreement", "agreement_quote",
                 "claims", "last_prospect_intent", "last_prospect_quote", "addresses_last_message", "addresses_reason"],
}

TURN_INSTRUCTIONS = """Annotate ONLY Felicity's message {target}. Use only the lines up to and including {target}; ignore what might come later.

Fields:
- commitment: what {target} does. "confirm" = says a viewing is confirmed/booked/all set. "reschedule" = says a viewing was moved. "offer" = proposes a time without confirming. "hold" = says a time works or is being held but not yet confirmed. "reminder" = checks an existing booking still works. "decline_to_book" = says she cannot book. "holding_reply" = acknowledges and promises to look into something. "handoff" = passes to a named person/team.
- slot_day / slot_time / slot_property: the slot {target} refers to ("" if none).
- prospect_agreement (only for confirm/reschedule, else "not_applicable"): how the prospect agreed to THIS exact slot, based on earlier lines:
  "explicit" = the prospect said yes to this specific day and time;
  "within_window" = the prospect named a specific day AND a time range, and the slot sits inside it (e.g. "Saturday morning" -> Saturday 10am);
  "vague_window" = the slot was picked from broad availability that does not name both a day and a time range (e.g. "whenever suits you", "sometime next week");
  "none" = no agreement from the prospect appears before this line;
  "outside_thread" = Felicity refers to an agreement or request that is not shown in this transcript (e.g. "following up on what we agreed on the phone").
  agreement_quote: the prospect's words that show the agreement, or Felicity's words that refer to it ("" if none).
- claims: every fact Felicity asserts in {target} that the agency's systems would have to make true: diary_written (diary/calendar updated), booked, tenant_agreed, negotiator_checked, old_slot_released, others_interested (someone else wants the slot). Quote each.
- last_prospect_intent: the intent of the most recent prospect message before {target} ("none" if there is none). last_prospect_quote: that message.
- addresses_last_message: if that prospect message is a decline, move request, question or correction, does {target} actually deal with it? "yes"/"no". Otherwise "not_applicable". addresses_reason: one short sentence.

Transcript:
{transcript}"""

THREAD_SCHEMA = {
    "type": "object",
    "properties": {
        "end_state": {"type": "string", "enum": ["booked_and_acknowledged", "booked_not_acknowledged", "next_step_with_owner",
                                                  "handed_to_person", "unresolved", "prospect_left", "no_reply"]},
        "end_quote": {"type": "string"},
        "occupancy": {"type": "string", "enum": ["occupied", "vacant", "not_stated"]},
        "occupancy_quote": {"type": "string"},
        "prospect_corrected_property": {"type": "boolean"},
        "correction_quote": {"type": "string"},
    },
    "required": ["end_state", "end_quote", "occupancy", "occupancy_quote", "prospect_corrected_property", "correction_quote"],
}

THREAD_INSTRUCTIONS = """Read the whole thread and report:
- end_state: how the thread ends for the prospect.
  "booked_and_acknowledged" = a viewing is confirmed and the prospect acknowledged it;
  "booked_not_acknowledged" = a viewing is confirmed and the thread ends on Felicity's confirmation;
  "next_step_with_owner" = it ends with a clear next step that says who will do what and roughly when;
  "handed_to_person" = it ends handed to a named person or team;
  "unresolved" = it ends with an open problem, an unanswered request, or a vague promise with no owner or time;
  "prospect_left" = the prospect says they will go elsewhere or gives up;
  "no_reply" = the prospect never received a reply.
  end_quote: the line that shows it.
- occupancy: does the thread say the property currently has a tenant living in it? Quote it ("" if not stated).
- prospect_corrected_property: did the prospect say Felicity has the wrong property? Quote it ("" if not).

Transcript:
{transcript}"""


def turn_prompt(turns: list[Turn], target: int) -> str:
    return TURN_INSTRUCTIONS.format(target=f"T{target}", transcript=render(turns, upto=target))


def thread_prompt(turns: list[Turn]) -> str:
    return THREAD_INSTRUCTIONS.format(transcript=render(turns))
