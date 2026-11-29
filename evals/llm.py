"""One structured call to Claude through the Claude Code CLI (`claude -p`).

Why the CLI: it uses the reviewer's existing Claude login, so no API key is needed.
Every call is isolated: our own system prompt, no tools, no settings, no MCP servers,
no saved session. The raw request and response are written to disk so a run can be
audited and the report rebuilt without calling Claude again.
"""

import json
import subprocess
import time
from pathlib import Path

MODEL = "claude-sonnet-5-5"


class LLMError(RuntimeError):
    pass


def call(*, system: str, prompt: str, schema: dict, raw_path: Path, model: str = MODEL, retries: int = 2) -> dict:
    if raw_path.exists():
        cached = json.loads(raw_path.read_text())
        if cached.get("ok"):
            return cached["output"]
    cmd = [
        "claude", "-p", prompt,
        "--system-prompt", system,
        "--json-schema", json.dumps(schema),
        "--output-format", "json",
        "--model", model,
        "--tools", "",
        "--setting-sources", "",
        "--strict-mcp-config",
        "--no-session-persistence",
    ]
    last_err = ""
    for attempt in range(retries + 1):
        started = time.time()
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=raw_path.parent, timeout=300)
        elapsed = round(time.time() - started, 2)
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            last_err = f"non-JSON output: {proc.stdout[:300]} {proc.stderr[:300]}"
            continue
        output = data.get("structured_output")
        if data.get("is_error") or output is None:
            last_err = f"error result: {str(data.get('result'))[:300]}"
            continue
        raw_path.write_text(json.dumps({
            "ok": True, "model": model, "attempt": attempt, "seconds": elapsed,
            "cost_usd": data.get("total_cost_usd"), "system": system, "prompt": prompt,
            "schema": schema, "output": output,
        }, indent=2))
        return output
    raw_path.write_text(json.dumps({"ok": False, "error": last_err, "prompt": prompt}, indent=2))
    raise LLMError(last_err)
