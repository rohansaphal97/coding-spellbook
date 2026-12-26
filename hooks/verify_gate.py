#!/usr/bin/env python3
"""Stop hook: make Claude start the `verifier` sub-agent after a turn that
changed files or did web research.

Contract (Claude Code Stop hook):
  stdin  : JSON with `stop_hook_active`, `transcript_path`, `cwd`
  stdout : {"decision": "block", "reason": ...} to make Claude continue,
           or nothing to let Claude stop
  exit   : always 0. A broken gate must never block work; errors go to stderr.

Standard library only, so it runs with the system python3.

Settings (environment variables):
  SPELLBOOK_VERIFY=off       turn the gate off (also: 0, false, no)
  SPELLBOOK_VERIFIER=<name>  the agent to ask for (default: coding-spellbook:verifier)
A call counts as a verifier run when the agent name (after any "plugin:" prefix) is "verifier", or when
it is the agent that SPELLBOOK_VERIFIER names.

Known gaps (accepted):
  - A message that the user types while Claude works starts a new turn, so
    edits before it are not counted.
  - The shell-write check uses text patterns. It misses writes such as
    `python -c "open(...,'w')"`, and text such as `echo "->"` can trigger it.
"""

import json
import os
import re
import sys

EDIT_TOOLS = frozenset({"Edit", "Write", "NotebookEdit", "MultiEdit"})
RESEARCH_TOOLS = frozenset({"WebSearch", "WebFetch"})
AGENT_TOOLS = frozenset({"Agent", "Task"})
VERIFIER_NAME = "verifier"  # an agent counts as a verifier when its last name segment is this
DEFAULT_AGENT = "coding-spellbook:verifier"  # the agent that the block reason asks for
OFF_VALUES = frozenset({"off", "0", "false", "no"})
VERIFIER_FILE_MARKER = "agents/verifier.md"  # a stand-in agent told to follow this file
MAX_VERIFIER_RUNS = 2  # per user prompt; after this, allow the stop and warn the user
MAX_FILES_IN_REASON = 20

# A shell redirect into a real file: >, >>, 2>f, &>f. Not >&1, not /dev/null.
_REDIRECT = re.compile(r">{1,2}(?!&)\s*(?!/dev/null)[^\s&|;]")
_WRITE_COMMANDS = re.compile(
    r"\b(sed\s+-i|tee|mv|cp|rm|mkdir|touch|truncate|"
    r"git\s+(commit|apply|checkout|reset|restore|stash))\b"
)


def log_error(message):
    print(f"[verify_gate] {message}", file=sys.stderr)


def content_blocks(entry):
    """Return the message content (str or list of dict blocks), or None."""
    message = entry.get("message")
    if not isinstance(message, dict):
        return None
    content = message.get("content")
    if isinstance(content, list):
        return [block for block in content if isinstance(block, dict)]
    return content if isinstance(content, str) else None


def is_real_user_prompt(entry):
    """True for a prompt that the user typed (not a tool result or hook text)."""
    if entry.get("type") != "user" or entry.get("isMeta") or entry.get("isSidechain"):
        return False
    content = content_blocks(entry)
    if isinstance(content, str):
        return True
    return bool(content) and any(b.get("type") != "tool_result" for b in content)


def tool_uses(entry):
    if entry.get("type") != "assistant" or entry.get("isSidechain"):
        return []
    content = content_blocks(entry)
    if not isinstance(content, list):
        return []
    return [b for b in content if b.get("type") == "tool_use"]


def error_result_ids(entry):
    """IDs of tool calls whose result is an error (for example, an unknown agent)."""
    if entry.get("type") != "user" or entry.get("isSidechain"):
        return set()
    content = content_blocks(entry)
    if not isinstance(content, list):
        return set()
    return {b.get("tool_use_id") for b in content
            if b.get("type") == "tool_result" and b.get("is_error")}


def current_turn_tool_uses(path):
    """Stream the transcript. Return the tool calls after the last real user prompt,
    without the calls that ended in an error.

    Memory is proportional to one turn, not to the whole transcript.
    """
    turn, failed = [], set()
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if '"user"' not in line and "tool_use" not in line:
                continue
            try:
                entry = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if not isinstance(entry, dict):
                continue
            if is_real_user_prompt(entry):
                turn, failed = [], set()
            else:
                turn.extend(tool_uses(entry))
                failed |= error_result_ids(entry)
    return [use for use in turn if use.get("id") not in failed]


def requested_agent():
    return os.environ.get("SPELLBOOK_VERIFIER", "").strip() or DEFAULT_AGENT


def gate_is_off():
    return os.environ.get("SPELLBOOK_VERIFY", "").strip().lower() in OFF_VALUES


def bash_writes(command):
    return bool(_REDIRECT.search(command) or _WRITE_COMMANDS.search(command))


def is_verifier_call(name, args):
    if name not in AGENT_TOOLS:
        return False
    subagent = str(args.get("subagent_type", "")).lower()
    if subagent.split(":")[-1] == VERIFIER_NAME or subagent == requested_agent().lower():
        return True
    return VERIFIER_FILE_MARKER in str(args.get("prompt", ""))


def classify(uses):
    """Return (changed_files, did_shell_write, did_research, verifier_runs).

    Only work AFTER the last verifier call counts: a verifier call resets the totals.
    """
    changed_files, shell_write, research, runs = [], False, False, 0
    for use in uses:
        name = use.get("name")
        args = use.get("input") if isinstance(use.get("input"), dict) else {}
        if is_verifier_call(name, args):
            changed_files, shell_write, research = [], False, False
            runs += 1
        elif name in EDIT_TOOLS:
            path = args.get("file_path") or args.get("notebook_path") or "(unknown file)"
            if path not in changed_files:
                changed_files = [*changed_files, path]
        elif name == "Bash" and bash_writes(str(args.get("command", ""))):
            shell_write = True
        elif name in RESEARCH_TOOLS:
            research = True
    return changed_files, shell_write, research, runs


def describe_work(changed_files, shell_write, research):
    """Lines that name the unverified work: the trigger, the files, any shell writes."""
    triggers = []
    if changed_files or shell_write:
        triggers.append("changes")
    if research:
        triggers.append("research")
    lines = [" + ".join(triggers)]
    if changed_files:
        shown = ", ".join(changed_files[:MAX_FILES_IN_REASON])
        hidden = len(changed_files) - MAX_FILES_IN_REASON
        lines.append(f"Changed files: {shown}" + (f" (+{hidden} more)" if hidden > 0 else ""))
    if shell_write:
        lines.append("A shell command also wrote files.")
    return lines


def build_reason(changed_files, shell_write, research, runs):
    trigger, *details = describe_work(changed_files, shell_write, research)
    lines = [f"Verification required ({trigger}) before you stop. "
             f"This is verifier run {runs + 1} of {MAX_VERIFIER_RUNS}.", *details]
    if shell_write:
        lines.append("Include the files that the shell command wrote.")
    lines.append(
        f"Start the `{requested_agent()}` sub-agent now. Give it: the user's request, "
        "the plan and its success criteria, the changed files, the test command, "
        "and the claims with their sources (for research). Then report its verdict "
        "to the user. If it reports FAIL, fix the problem one time, report the fix, "
        "and say that the fix was not verified again.")
    return "\n".join(lines)


def decide(payload):
    """Return the block decision, or None to let Claude stop."""
    if not isinstance(payload, dict):
        raise TypeError("payload is not a JSON object")
    if gate_is_off():
        return None
    files, shell_write, research, runs = classify(
        current_turn_tool_uses(payload["transcript_path"]))
    if not (files or shell_write or research):
        return None
    # Never block twice in a row (stop_hook_active) or past the run limit.
    # Warn the user instead, so an unverified fix is never silent.
    if payload.get("stop_hook_active") or runs >= MAX_VERIFIER_RUNS:
        why = (f"verifier limit reached ({MAX_VERIFIER_RUNS} runs)"
               if runs >= MAX_VERIFIER_RUNS else "changes after the last hook block")
        trigger, *details = describe_work(files, shell_write, research)
        return {"systemMessage": (
            f"verify_gate: {why}. The last {trigger} were not verified. " + " ".join(details))}
    return {"decision": "block", "reason": build_reason(files, shell_write, research, runs)}


def main():
    try:
        result = decide(json.loads(sys.stdin.read()))
        if result is not None:
            print(json.dumps(result))
    except Exception as error:  # noqa: BLE001 — the gate must fail open
        log_error(f"skipped verification: {type(error).__name__}: {error}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
