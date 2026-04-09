#!/usr/bin/env python3
"""
PreToolUse Bash hook — blocks disallowed command patterns.

Place this file anywhere accessible and point to it from ~/.claude/settings.json:

  "PreToolUse": [
    {
      "matcher": "Bash",
      "hooks": [
        { "type": "command", "command": "python3 /path/to/pre_bash_check.py" }
      ]
    }
  ]
"""
import sys
import json
import re

data = json.load(sys.stdin)
cmd = data.get("tool_input", {}).get("command", "")


def deny(reason):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)


# Block: && chaining — use separate Bash tool calls instead
if "&&" in cmd:
    deny("Command contains &&. Use separate Bash tool calls instead of chaining.")

# Block: inline python — write a script file instead (also prevents the hook
# script itself from being bypassed by an inline rewrite)
if "python3 -c" in cmd or "python -c" in cmd:
    deny("Do not use python3 -c with inline code. Write a script file instead.")

# Block: $() command substitution — use separate commands and store results
# in variables via multiple Bash tool calls, or use backticks-free alternatives
if "$(" in cmd:
    deny(
        "Command contains $() (command substitution). "
        "Instead, break this into separate Bash tool calls: "
        "1) Run the inner command first to get its output, "
        "2) Then use that value directly in the next command. "
        "For example, instead of SESSION=\"name-$(date +%s)\", "
        "first call 'date +%s' alone, then use the literal result."
    )

# Block: cd <path>; <command> — bare repository attack vector; forces use of
# git -C <path> or absolute paths, both of which can be permanently approved
if re.search(r"^\s*cd\s+\S+\s*;", cmd):
    deny(
        "Compound commands with cd and git require approval to prevent bare repository attacks. "
        "Use git -C <path> or absolute paths instead."
    )
