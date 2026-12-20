"""Print the commands an agent ran and what it said, from a run's transcript.jsonl.

    python scripts/show_transcript.py runs/codex/mail-incident-t1-a1
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def lines(folder: Path):
    for raw in (folder / "transcript.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            row = json.loads(raw)
        except ValueError:
            yield "RAW", raw
            continue
        item = row.get("item") or {}
        if row.get("type") == "item.completed":  # codex
            if item.get("type") == "command_execution":
                yield "CMD", f"{item.get('command')}  [exit {item.get('exit_code')}]"
                yield "OUT", item.get("aggregated_output") or ""
            elif item.get("type") in ("agent_message", "reasoning"):
                yield "SAY" if item["type"] == "agent_message" else "THINK", item.get("text") or ""
        elif row.get("type") == "assistant":  # claude
            for part in row["message"]["content"]:
                if part["type"] == "tool_use":
                    yield "CMD", str(part["input"].get("command"))
                elif part["type"] == "text":
                    yield "SAY", part["text"]
        elif row.get("type") == "user":
            for part in row["message"]["content"]:
                if isinstance(part, dict) and part.get("type") == "tool_result":
                    content = part["content"]
                    yield "OUT", content if isinstance(content, str) else " ".join(c.get("text", "") for c in content)


def main() -> int:
    width = 400
    for kind, text in lines(Path(sys.argv[1])):
        print(f"{kind:<5} {' / '.join(text.strip().splitlines())[:width]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
