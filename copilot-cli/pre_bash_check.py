#!/usr/bin/env python3
"""
PreToolUse Bash hook — blocks disallowed command patterns.
"""
import sys
import json
import re

import datetime

LOG_FILE = "/home/aikenyon/.copilot/hooks/hook_debug.log"

raw = sys.stdin.read()
with open(LOG_FILE, "a") as f:
    f.write(f"\n--- {datetime.datetime.now().isoformat()} ---\n")
    f.write(f"RAW INPUT: {raw}\n")

try:
    data = json.loads(raw)
except json.JSONDecodeError as e:
    with open(LOG_FILE, "a") as f:
        f.write(f"JSON PARSE ERROR: {e}\n")
    sys.exit(0)

with open(LOG_FILE, "a") as f:
    f.write(f"PARSED DATA KEYS: {list(data.keys())}\n")

cmd = data.get("tool_input", {}).get("command", "")
# Copilot CLI sends toolArgs as a JSON string; support both formats
if not cmd:
    tool_args = data.get("toolArgs", "{}")
    try:
        cmd = json.loads(tool_args).get("command", "")
    except (json.JSONDecodeError, AttributeError):
        cmd = ""

with open(LOG_FILE, "a") as f:
    f.write(f"CMD: {cmd!r}\n")


def deny(reason):
    with open(LOG_FILE, "a") as f:
        f.write(f"DENYING: {reason}\n")
    print(json.dumps({
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }))
    sys.exit(0)


if "&&" in cmd:
    deny("Command contains &&. Use separate Bash tool calls instead of chaining.")

if "$(" in cmd:
    deny("Command contains $() command substitution. Use a fixed value or separate Bash tool call instead.")

# Check for pipes but not stderr redirect (2>&1 is fine)
_cmd_stripped = re.sub(r"\d*>&?\d*", "", cmd)
if "|" in _cmd_stripped:
    deny("Command contains a pipe. Use separate Bash tool calls — pipes hide output and have dedicated tool alternatives (Grep, Read with limit, etc).")

if "python3 -c" in cmd or "python -c" in cmd:
    deny("Do not use python3 -c with inline code. Write a script file instead.")

# Block: cd <path>; <command> — bare repository attack vector and confusing working dir
if re.search(r"^\s*cd\s+\S+\s*;", cmd):
    deny(
        "Compound commands with cd and git require approval to prevent bare repository attacks. "
        "Use git -C <path> or absolute paths instead."
    )

# Block git remote-write operations — only during active TDD sessions.
# Check for claude-tdd-harness.json in cwd or any parent to detect active session.
import os
from pathlib import Path

def _tdd_session_active() -> bool:
    cwd = Path(os.getcwd())
    for parent in [cwd, *cwd.parents]:
        if (parent / "claude-tdd-harness.json").exists():
            return True
    return False

_cmd_for_git_check = re.split(r"\s+-m\s+", cmd, maxsplit=1)[0]
if re.search(r"\bgit\s+(push|pull|fetch|clone)\b", _cmd_for_git_check):
    if _tdd_session_active():
        deny(
            "git push/pull/fetch/clone is not allowed during TDD sessions. "
            "Only git add and git commit are permitted."
        )
