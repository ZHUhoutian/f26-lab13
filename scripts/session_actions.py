#!/usr/bin/env python3
"""List what a Claude Code session did, in order, from its JSONL record.

Usage: python3 scripts/session_actions.py ~/.claude/projects/<project>/<session>.jsonl

Prints one numbered line per event:
  USER   a message the user typed
  RUN    a shell command (its description, then its first line)
  READ   a file read with the Read tool
  WRITE  a file created/overwritten with the Write tool
  EDIT   a file changed with the Edit tool
  SAY    text the agent showed the user (first 100 characters)
Tool calls whose result came back as an error are marked [ERROR].
Shell commands that look like they change files (redirects, sed -i,
python writing a file, git commit, ...) are marked [MODIFIES?]; that is a
text heuristic, so check those lines by hand.
"""

import json
import re
import sys

WRITES_IN_SHELL = re.compile(
    r"(^|[^2&])>>?\s*[^&\s/]|sed -i|open\([^)]*['\"][wa]['\"]|\.write\(|git (commit|merge|checkout|branch -d)|mvn [^|]*package|rm "
)


def one_line(text, limit=100):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def user_text(content):
    """The words the user typed, without harness reminders; None for tool results."""
    if isinstance(content, str):
        parts = [content]
    else:
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
    text = re.sub(r"<(system-reminder|ide_opened_file|ide_selection)>.*?</\1>", "", "\n".join(parts), flags=re.S)
    return text.strip() or None


def main(path):
    events, errors = [], set()
    with open(path, encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    for rec in records:
        if rec.get("type") != "user" or rec.get("isSidechain"):
            continue
        content = (rec.get("message") or {}).get("content")
        if isinstance(content, list):
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error"):
                    errors.add(b.get("tool_use_id"))

    seen = set()
    for rec in records:
        if rec.get("isSidechain") or rec.get("type") not in ("user", "assistant"):
            continue
        ts = rec.get("timestamp", "")[11:19]
        content = (rec.get("message") or {}).get("content")
        if rec["type"] == "user":
            text = user_text(content)
            if text:
                events.append((ts, "USER", one_line(text), ""))
            continue
        for b in content if isinstance(content, list) else []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text" and b.get("text", "").strip():
                events.append((ts, "SAY", one_line(b["text"]), ""))
            if b.get("type") != "tool_use" or b.get("id") in seen:
                continue
            seen.add(b.get("id"))
            name, inp = b.get("name"), b.get("input") or {}
            mark = " [ERROR]" if b.get("id") in errors else ""
            if name == "Bash":
                cmd = inp.get("command", "")
                if WRITES_IN_SHELL.search(cmd):
                    mark += " [MODIFIES?]"
                first = cmd.strip().splitlines()[0] if cmd.strip() else ""
                events.append((ts, "RUN", one_line(inp.get("description", "")) + mark, one_line(first, 140)))
            elif name in ("Read", "Write", "Edit"):
                events.append((ts, name.upper(), inp.get("file_path", "") + mark, ""))
            else:
                events.append((ts, name, one_line(json.dumps(inp)) + mark, ""))

    for i, (ts, kind, what, detail) in enumerate(events, 1):
        print(f"{i:3} {ts} {kind:5} {what}")
        if detail:
            print(f"{'':16}$ {detail}")


if __name__ == "__main__":
    main(sys.argv[1])
