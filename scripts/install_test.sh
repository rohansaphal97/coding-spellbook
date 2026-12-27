#!/usr/bin/env bash
# Install test for criterion 6. Part 1 needs no login; part 2 (--live) makes three small Claude calls.
#
# Part 1, in a new empty home (HOME and CLAUDE_CONFIG_DIR point to a temp folder):
#   - add this repo as a marketplace and install the plugin;
#   - check the skill, agent and hook counts that `claude plugin details` reports;
#   - run rules/install.sh: install, install again (no change), uninstall, install.
# Part 2 (--live), with your normal login, in a temp git project, with the plugin loaded by
# --plugin-dir and your own settings left out (--setting-sources project):
#   - the session lists every plugin agent and skill;
#   - a turn that changes a test starts the verifier exactly once.
#
# Usage: scripts/install_test.sh [--live]
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }

want_skills=$(( $(find "$REPO/skills" -mindepth 1 -maxdepth 1 -type d | wc -l) + $(find "$REPO/commands" -name '*.md' | wc -l) ))
want_agents=$(find "$REPO/agents" -name '*.md' | wc -l)

echo "== part 1: clean home"
(
  export HOME="$WORK/home" CLAUDE_CONFIG_DIR="$WORK/home/.claude"
  mkdir -p "$CLAUDE_CONFIG_DIR"
  cd "$WORK"
  claude plugin marketplace add "$REPO" >/dev/null
  claude plugin install coding-spellbook@coding-spellbook >/dev/null
  details="$(claude plugin details coding-spellbook)"
  skills=$(sed -n 's/^ *Skills (\([0-9]*\)).*/\1/p' <<<"$details")
  agents=$(sed -n 's/^ *Agents (\([0-9]*\)).*/\1/p' <<<"$details")
  hooks=$(sed -n 's/^ *Hooks (\([0-9]*\)).*/\1/p' <<<"$details")
  [ "$skills" = "$want_skills" ] || fail "skills+commands: got $skills, want $want_skills"
  [ "$agents" = "$want_agents" ] || fail "agents: got $agents, want $want_agents"
  [ "${hooks:-0}" -ge 1 ] || fail "no hooks"
  echo "plugin: $skills skills+commands, $agents agents, $hooks hook events"

  rules="$CLAUDE_CONFIG_DIR/rules/coding-spellbook"
  n_rules=$(find "$REPO/rules" -name '*.md' | wc -l)
  bash "$REPO/rules/install.sh" >/dev/null
  [ "$(find "$rules" -name '*.md' | wc -l)" = "$n_rules" ] || fail "rules not installed"
  for f in "$REPO"/rules/*.md; do cmp -s "$f" "$rules/$(basename "$f")" || fail "rule differs: $f"; done
  bash "$REPO/rules/install.sh" | grep -q "^0 file(s) changed" || fail "second install changed files"
  bash "$REPO/rules/install.sh" --uninstall >/dev/null
  [ "$(find "$rules" -name '*.md' 2>/dev/null | wc -l)" = 0 ] || fail "uninstall left rules"
  bash "$REPO/rules/install.sh" >/dev/null
  echo "rules: install, re-install, uninstall and install work ($n_rules files)"
)

[ "${1:-}" = "--live" ] || { echo "part 2 skipped (add --live to run it)"; echo "install test: ok"; exit 0; }

echo "== part 2: live session"
proj="$WORK/proj"
mkdir -p "$proj/tests"
cd "$proj"
git init -q
printf 'def add(a, b):\n    return a + b\n' > calc.py
printf 'import unittest\nfrom calc import add\n\n\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(1, 1), 2)\n' > tests/test_calc.py
touch tests/__init__.py
git add -A
git -c user.email=test@example.com -c user.name=test commit -qm base
common=(--plugin-dir "$REPO" --setting-sources project --strict-mcp-config --output-format stream-json --verbose)

echo 'Reply with the single word: ready' | claude -p "${common[@]}" --model haiku > init.jsonl
python3 - "$want_agents" "$want_skills" <<'EOF' || fail "plugin not loaded in the session"
import json, sys
init = next(json.loads(l) for l in open("init.jsonl") if '"subtype":"init"' in l.replace(" ", ""))
agents = [a for a in init.get("agents", []) if a.startswith("coding-spellbook:")]
skills = [s for s in init.get("skills", []) if s.startswith("coding-spellbook:")]
print(f"session: {len(agents)} plugin agents, {len(skills)} plugin skills")
slash = [c for c in init.get("slash_commands", []) if c.startswith("coding-spellbook:")]
print(f"session: {len(slash)} plugin slash commands (skills + commands)")
sys.exit(0 if len(agents) == int(sys.argv[1]) and len(slash) == int(sys.argv[2]) and skills else 1)
EOF

echo 'Read tests/test_calc.py and say in one sentence what it tests. Do not change any file.' \
  | claude -p "${common[@]}" --model sonnet --allowedTools "Read Glob Grep Agent" > control.jsonl
python3 <<'EOF' || fail "a turn without changes started the verifier"
import json
calls = [c["input"].get("subagent_type") for l in open("control.jsonl") for d in [json.loads(l)]
         if d.get("type") == "assistant" for c in d["message"]["content"]
         if c.get("type") == "tool_use" and c["name"] in ("Agent", "Task")]
print(f"verifier runs after a turn with no change: {len([c for c in calls if c and c.split(':')[-1] == 'verifier'])}")
raise SystemExit(1 if any(c and c.split(":")[-1] == "verifier" for c in calls) else 0)
EOF

echo 'Add one more test method to tests/test_calc.py that checks add(2, 3) == 5. Then run python3 -m unittest discover -s tests and report the result.' \
  | claude -p "${common[@]}" --model sonnet --permission-mode acceptEdits \
      --allowedTools "Read Edit Write Glob Grep Bash(python3 -m unittest:*) Agent" > run.jsonl
python3 <<'EOF' || fail "the verifier did not start exactly once"
import json
calls = [c["input"].get("subagent_type") for l in open("run.jsonl") for d in [json.loads(l)]
         if d.get("type") == "assistant" for c in d["message"]["content"]
         if c.get("type") == "tool_use" and c["name"] in ("Agent", "Task")]
runs = [c for c in calls if c and c.split(":")[-1] == "verifier"]
print(f"verifier runs after a test change: {len(runs)}")
raise SystemExit(0 if len(runs) == 1 else 1)
EOF
echo "install test: ok"
