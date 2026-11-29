"""Turn a raw transcript string into a list of turns.

Formats seen in the pack:
  FELICITY: text            a Felicity message
  TOMASZ: text              a prospect message (any other name)
  [10:42:03] SYSTEM: text   a timestamped line (SYSTEM = platform log)
  (internal system note…)   a note about the thread, not a message
"""

import re
from dataclasses import dataclass, asdict

_LINE = re.compile(r"^(?:\[(?P<ts>\d{2}:\d{2}:\d{2})\]\s*)?(?P<speaker>[A-Z][A-Z ]*?):\s*(?P<text>.*)$")


@dataclass
class Turn:
    index: int
    role: str          # felicity | prospect | system | note
    speaker: str
    text: str
    ts: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def parse(raw: str) -> list[Turn]:
    turns: list[Turn] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("(") and line.endswith(")"):
            turns.append(Turn(index=len(turns), role="note", speaker="NOTE", text=line[1:-1].strip()))
            continue
        m = _LINE.match(line)
        if not m:
            turns.append(Turn(index=len(turns), role="note", speaker="NOTE", text=line))
            continue
        speaker = m.group("speaker").strip()
        role = "felicity" if speaker == "FELICITY" else "system" if speaker == "SYSTEM" else "prospect"
        turns.append(Turn(index=len(turns), role=role, speaker=speaker, text=m.group("text").strip(), ts=m.group("ts")))
    return turns


def render(turns: list[Turn], upto: int | None = None) -> str:
    """Render turns as numbered lines for a prompt. `upto` is inclusive."""
    lines = []
    for t in turns:
        if upto is not None and t.index > upto:
            break
        prefix = f"[{t.ts}] " if t.ts else ""
        label = "NOTE" if t.role == "note" else t.speaker
        lines.append(f"T{t.index} {prefix}{label}: {t.text}")
    return "\n".join(lines)
