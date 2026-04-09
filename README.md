# claude-block-risky-calls

A Claude Code `PreToolUse` hook that blocks risky Bash command patterns — and keeps Claude from getting stuck.

## The problem it solves

Claude Code asks for approval before running commands that match no permanent allow rule. Some patterns can never be permanently approved because they're too broad or genuinely dangerous:

- `cmd1 && cmd2` — chained commands hide what's actually running
- `python3 -c "..."` — inline scripts can't be reviewed or approved by pattern
- `cd /some/path; git ...` — bare repository attack vector; `cd` changes the working directory before git runs, making the effective repo unpredictable

Without a hook, Claude will keep trying these patterns, hitting manual approval prompts, or stopping entirely when it can't find a way forward.

**With the hook**, Claude gets a clear denial message explaining exactly what alternative to use. Because those alternatives (`git -C <path>`, absolute paths, script files) are specific and predictable, they can be permanently approved in `settings.json` — so Claude never gets stuck and never has to interrupt you.

## How it works

The hook reads the Bash tool input on stdin (JSON), checks the command against a set of blocked patterns, and returns a `deny` decision with a human-readable reason if any pattern matches. Claude receives the reason and automatically adjusts its approach.

Blocked patterns:

| Pattern | Why blocked | What to use instead |
|---|---|---|
| `cmd1 && cmd2` | Hides what runs; can't be approved by pattern | Separate `Bash` tool calls |
| `python3 -c "..."` | Inline scripts can't be reviewed or approved | Write a `.py` file, then run it |
| `cd /path; cmd` | Changes working dir before command runs; bare repo risk | `git -C /path` or absolute paths |

## Setup

1. Copy `pre_bash_check.py` to `~/.claude/hooks/pre_bash_check.py` (or anywhere you prefer).

2. Merge the hook into your `~/.claude/settings.json` (see `settings.example.json`):

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 /home/YOUR_USERNAME/.claude/hooks/pre_bash_check.py"
          }
        ]
      }
    ]
  }
}
```

3. Optionally add permanent approvals for the safe alternatives so Claude never needs to ask:

```json
{
  "permissions": {
    "allow": [
      "Bash(git -C:*)",
      "Bash(python3 /home/YOUR_USERNAME/.claude/hooks:*)"
    ]
  }
}
```

---

## GitHub Copilot CLI

The `copilot-cli/` folder contains the same hook adapted for [GitHub Copilot CLI](https://docs.github.com/copilot/concepts/agents/about-copilot-cli).

Copilot CLI uses a different hook format — a `hooks.json` file with a flat `permissionDecision` output (no `hookSpecificOutput` wrapper). The hook also reads the command from `toolArgs` (a JSON string) rather than `tool_input`.

### Setup

1. Copy both files to your user-level hooks directory:

```bash
mkdir -p ~/.copilot/hooks
cp copilot-cli/pre_bash_check.py ~/.copilot/hooks/pre_bash_check.py
cp copilot-cli/hooks.json ~/.copilot/hooks/hooks.json
```

2. Edit `~/.copilot/hooks/hooks.json` and replace `YOUR_USERNAME` with your actual username:

```json
{
  "version": 1,
  "hooks": {
    "preToolUse": [
      {
        "type": "command",
        "bash": "python3 /home/YOUR_USERNAME/.copilot/hooks/pre_bash_check.py",
        "cwd": ".",
        "timeoutSec": 10
      }
    ]
  }
}
```

3. Restart Copilot CLI. The hook will now apply to **all sessions** globally.

### Repository-level hooks

You can also scope the hook to a single project by placing `hooks.json` in `.github/hooks/` in your repo. Copilot CLI loads both user-level (`~/.copilot/hooks/`) and repo-level (`.github/hooks/`) hooks simultaneously.

### How it differs from the Claude version

| | Claude Code | GitHub Copilot CLI |
|---|---|---|
| Hook config | `~/.claude/settings.json` | `~/.copilot/hooks/hooks.json` |
| Input key | `tool_input.command` | `toolArgs` (JSON string) |
| Deny output | `hookSpecificOutput.permissionDecision` | `permissionDecision` (flat) |
| Scope | `matcher: "Bash"` | `preToolUse` array, all tools |

---

## Requirements

- Python 3.6+
- Claude Code with hooks support, **or** GitHub Copilot CLI

## Adding patterns

Edit `pre_bash_check.py` and add a new check before the final `sys.exit(0)` — the pattern, a `deny()` call with a message telling Claude what to do instead.

## When Claude hits a prompt with no "Always allow" option

Sometimes Claude tries a command that doesn't match any existing block rule, and the approval dialog has no permanent option — only **Yes / No**. This means the pattern is too broad or unpredictable to approve safely. The right fix is to block it in the hook so Claude is forced to find a safer alternative.

**What to do:**

1. **Copy the exact command** shown in the approval prompt.
2. Click **No**.
3. Paste the command back into the chat along with a message like:

> The command below triggered an approval prompt with no permanent allow option. Please update the hook at `~/.claude/hooks/pre_bash_check.py` (see https://github.com/RandyHaylor/claude-block-risky-calls) to block this pattern and tell Claude what safer alternative to use instead.
>
> ```
> <paste command here>
> ```

Claude will add the block, test it, and from that point on it will automatically use the safer alternative — no more prompts for that pattern.
