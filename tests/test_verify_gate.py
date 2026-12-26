"""Tests for hooks/verify_gate.py, the Stop hook that starts the verifier sub-agent.

Runs under pytest, or under unittest through tests/pytest_shim.py when pytest is not installed.
"""

import io
import json
import os
import sys
from pathlib import Path

try:
    import pytest
    HAVE_PYTEST = True
except ImportError:  # no pytest on this machine: run the same functions under unittest
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import pytest_shim as pytest
    HAVE_PYTEST = False

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))
import verify_gate  # noqa: E402


# ---------- transcript builders ----------

def user_prompt(text="do the task", **extra):
    return {"type": "user", "message": {"role": "user", "content": text}, **extra}


def tool_result():
    return {
        "type": "user",
        "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "x", "content": "ok"}]},
    }


def tool_use(name, tool_input=None, **extra):
    return {
        "type": "assistant",
        "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "t", "name": name, "input": tool_input or {}}]},
        **extra,
    }


def write_transcript(tmp_path, entries, raw_lines=()):
    path = tmp_path / "t.jsonl"
    lines = [json.dumps(e) for e in entries] + list(raw_lines)
    path.write_text("\n".join(lines) + "\n")
    return str(path)


def payload(path, active=False):
    return {"stop_hook_active": active, "transcript_path": path, "cwd": "/tmp"}


# ---------- decide(): block cases ----------

@pytest.fixture(autouse=True) if HAVE_PYTEST else (lambda f: f)
def _clean_env(monkeypatch):
    monkeypatch.delenv("SPELLBOOK_VERIFY", raising=False)
    monkeypatch.delenv("SPELLBOOK_VERIFIER", raising=False)


def test_edit_in_turn_blocks_and_names_file(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a/b.py"}), tool_result()])
    result = verify_gate.decide(payload(p))
    assert result["decision"] == "block"
    assert "/a/b.py" in result["reason"]
    assert "verifier" in result["reason"]


def test_write_and_notebook_edit_block(tmp_path):
    for name, key in [("Write", "file_path"), ("NotebookEdit", "notebook_path")]:
        p = write_transcript(tmp_path, [user_prompt(), tool_use(name, {key: "/x"})])
        assert verify_gate.decide(payload(p))["decision"] == "block"


def test_web_fetch_in_turn_blocks_as_research(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("WebFetch", {"url": "https://a.b"}), tool_result()])
    result = verify_gate.decide(payload(p))
    assert result["decision"] == "block"
    assert "research" in result["reason"]


@pytest.mark.parametrize("cmd", [
    "echo hi > out.txt", "sed -i 's/a/b/' f.py", "cat x | tee y",
    "mv a b", "cp a b", "rm -f a", "mkdir d", "touch f"])
def test_bash_that_writes_blocks(tmp_path, cmd):
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Bash", {"command": cmd})])
    assert verify_gate.decide(payload(p))["decision"] == "block"


# ---------- decide(): allow cases ----------

def test_read_only_turn_allows(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Read", {"file_path": "/a"}), tool_result()])
    assert verify_gate.decide(payload(p)) is None


@pytest.mark.parametrize("cmd", [
    "ls -la", "git status", "pytest -q 2>&1", "grep -r x . > /dev/null", "cat a | head"])
def test_bash_read_only_allows(tmp_path, cmd):
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Bash", {"command": cmd})])
    assert verify_gate.decide(payload(p)) is None


def test_no_tools_allows(tmp_path):
    p = write_transcript(tmp_path, [user_prompt()])
    assert verify_gate.decide(payload(p)) is None


@pytest.mark.parametrize("tool_name", ["Agent", "Task"])
def test_verifier_already_ran_allows(tmp_path, tool_name):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}), tool_result(),
        tool_use(tool_name, {"subagent_type": "verifier", "prompt": "check"})])
    assert verify_gate.decide(payload(p)) is None


def test_other_agent_does_not_count_as_verifier(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use("Agent", {"subagent_type": "Explore", "prompt": "x"})])
    assert verify_gate.decide(payload(p))["decision"] == "block"


def test_stop_hook_active_never_blocks(tmp_path):
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Edit", {"file_path": "/a"})])
    result = verify_gate.decide(payload(p, active=True))
    assert "decision" not in result
    assert "not verified" in result["systemMessage"]


def test_edit_before_last_user_prompt_allows(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt("first"), tool_use("Edit", {"file_path": "/a"}), tool_result(),
        user_prompt("second"), tool_use("Read", {"file_path": "/a"})])
    assert verify_gate.decide(payload(p)) is None


def test_meta_user_message_does_not_start_new_turn(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        user_prompt("hook feedback", isMeta=True)])
    assert verify_gate.decide(payload(p))["decision"] == "block"


def test_sidechain_entries_are_ignored(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}, isSidechain=True)])
    assert verify_gate.decide(payload(p)) is None


def test_unknown_lines_are_skipped(tmp_path):
    p = write_transcript(
        tmp_path, [user_prompt(), tool_use("Edit", {"file_path": "/a"})],
        raw_lines=["not json", '{"type": "system"}'])
    assert verify_gate.decide(payload(p))["decision"] == "block"


# ---------- review fixes (2026-11-01) ----------

def test_edit_after_verifier_blocks_again(tmp_path):
    """Only changes after the last verifier run count."""
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Agent", {"subagent_type": "verifier"}),
        tool_use("Edit", {"file_path": "/late.py"})])
    result = verify_gate.decide(payload(p))
    assert result["decision"] == "block"
    assert "/late.py" in result["reason"]


def test_research_after_verifier_blocks_again(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use("Agent", {"subagent_type": "verifier"}), tool_use("WebSearch", {})])
    assert "research" in verify_gate.decide(payload(p))["reason"]


@pytest.mark.parametrize("name", ["Verifier", "my-plugin:verifier"])
def test_verifier_name_variants_count(tmp_path, name):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use("Agent", {"subagent_type": name})])
    assert verify_gate.decide(payload(p)) is None


def test_multi_edit_blocks(tmp_path):
    p = write_transcript(tmp_path, [user_prompt(), tool_use("MultiEdit", {"file_path": "/m"})])
    assert verify_gate.decide(payload(p))["decision"] == "block"


@pytest.mark.parametrize("cmd", ["make &> build.log", "run 2>err.log", "a >> log.txt"])
def test_more_redirects_block(tmp_path, cmd):
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Bash", {"command": cmd})])
    assert verify_gate.decide(payload(p))["decision"] == "block"


def test_more_than_limit_files_says_how_many_more(tmp_path):
    edits = [tool_use("Edit", {"file_path": f"/f{i}"}) for i in range(25)]
    p = write_transcript(tmp_path, [user_prompt(), *edits])
    assert "(+5 more)" in verify_gate.decide(payload(p))["reason"]


def test_sidechain_user_prompt_does_not_reset_turn(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        user_prompt("sub-agent prompt", isSidechain=True)])
    assert verify_gate.decide(payload(p))["decision"] == "block"


def test_meta_list_prompt_does_not_reset_turn(tmp_path):
    meta = {"type": "user", "isMeta": True,
            "message": {"content": [{"type": "text", "text": "hook"}]}}
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Edit", {"file_path": "/a"}), meta])
    assert verify_gate.decide(payload(p))["decision"] == "block"


def test_non_dict_message_and_content_are_skipped(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), {"type": "assistant", "message": "oops"},
        {"type": "assistant", "message": {"content": ["str", 3]}},
        tool_use("Edit", {"file_path": "/a"})])
    assert verify_gate.decide(payload(p))["decision"] == "block"


def test_invalid_utf8_line_is_skipped(tmp_path):
    path = tmp_path / "t.jsonl"
    path.write_bytes(
        (json.dumps(user_prompt()) + "\n").encode()
        + b"\xff\xfe bad bytes\n"
        + (json.dumps(tool_use("Edit", {"file_path": "/a"})) + "\n").encode())
    assert verify_gate.decide(payload(str(path)))["decision"] == "block"


def test_empty_transcript_allows(tmp_path):
    path = tmp_path / "t.jsonl"
    path.write_text("")
    assert verify_gate.decide(payload(str(path))) is None


# ---------- run limit and run detection (2026-11-01) ----------

def tool_use_with_id(name, tool_input, use_id):
    return {
        "type": "assistant",
        "message": {"content": [
            {"type": "tool_use", "id": use_id, "name": name, "input": tool_input}]},
    }


def tool_error(use_id):
    return {
        "type": "user",
        "message": {"content": [
            {"type": "tool_result", "tool_use_id": use_id, "is_error": True,
             "content": "Agent type 'verifier' not found"}]},
    }


def test_failed_verifier_call_does_not_count(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use_with_id("Agent", {"subagent_type": "verifier"}, "v1"), tool_error("v1")])
    result = verify_gate.decide(payload(p))
    assert result["decision"] == "block"
    assert "/a" in result["reason"]


def test_stand_in_that_follows_verifier_md_counts(tmp_path):
    prompt = "Read ~/.claude/agents/verifier.md and follow its instructions."
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use("Agent", {"subagent_type": "general-purpose", "prompt": prompt})])
    assert verify_gate.decide(payload(p)) is None


def test_general_agent_without_verifier_md_does_not_count(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use("Agent", {"subagent_type": "general-purpose", "prompt": "review it"})])
    assert verify_gate.decide(payload(p))["decision"] == "block"


def test_second_run_is_requested_after_first(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Agent", {"subagent_type": "verifier"}),
        tool_use("Edit", {"file_path": "/fix"})])
    result = verify_gate.decide(payload(p))
    assert result["decision"] == "block"
    assert "run 2 of 2" in result["reason"]


def test_limit_reached_allows_stop_and_warns_user(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Agent", {"subagent_type": "verifier"}),
        tool_use("Edit", {"file_path": "/fix1"}),
        tool_use("Agent", {"subagent_type": "verifier"}),
        tool_use("Edit", {"file_path": "/fix2"})])
    result = verify_gate.decide(payload(p))
    assert "decision" not in result
    assert "/fix2" in result["systemMessage"]
    assert "not verified" in result["systemMessage"]


def test_active_stop_with_unverified_fix_warns_but_never_blocks(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use("Agent", {"subagent_type": "verifier"}),
        tool_use("Edit", {"file_path": "/fix"})])
    result = verify_gate.decide(payload(p, active=True))
    assert "decision" not in result
    assert "/fix" in result["systemMessage"]
    assert "not verified" in result["systemMessage"]


def test_active_stop_right_after_verifier_starts_is_silent(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use("Agent", {"subagent_type": "verifier"})])
    assert verify_gate.decide(payload(p, active=True)) is None


def test_limit_resets_on_new_user_prompt(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Agent", {"subagent_type": "verifier"}),
        tool_use("Agent", {"subagent_type": "verifier"}),
        user_prompt("next"), tool_use("Edit", {"file_path": "/b"})])
    assert verify_gate.decide(payload(p))["decision"] == "block"


# ---------- main(): I/O contract ----------

def run_main(monkeypatch, capsys, stdin_text):
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin_text))
    code = verify_gate.main()
    out, err = capsys.readouterr()
    return code, out, err


def test_main_prints_block_json(tmp_path, monkeypatch, capsys):
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Edit", {"file_path": "/a"})])
    code, out, _ = run_main(monkeypatch, capsys, json.dumps(payload(p)))
    assert code == 0
    assert json.loads(out)["decision"] == "block"


def test_main_prints_nothing_when_allowed(tmp_path, monkeypatch, capsys):
    p = write_transcript(tmp_path, [user_prompt()])
    code, out, _ = run_main(monkeypatch, capsys, json.dumps(payload(p)))
    assert (code, out) == (0, "")


def test_main_missing_transcript_allows_with_error(monkeypatch, capsys):
    code, out, err = run_main(
        monkeypatch, capsys, json.dumps(payload("/no/such/file.jsonl")))
    assert (code, out) == (0, "")
    assert "verify_gate" in err


@pytest.mark.parametrize("stdin_text", [
    "not json", "[1, 2]", "null", '{"stop_hook_active": false}',
    "[" * 100000 + "]" * 100000],
    ids=["not-json", "list", "null", "no-transcript-key", "deeply-nested"])
def test_main_bad_stdin_allows_with_error(monkeypatch, capsys, stdin_text):
    code, out, err = run_main(monkeypatch, capsys, stdin_text)
    assert (code, out) == (0, "")
    assert "verify_gate" in err


def test_script_exit_code_is_zero_as_subprocess(tmp_path):
    import subprocess
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Edit", {"file_path": "/a"})])
    proc = subprocess.run(
        [sys.executable, str(Path(verify_gate.__file__))],
        input=json.dumps(payload(p)), capture_output=True, text=True, check=False)
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["decision"] == "block"


# ---------- settings (coding-spellbook) ----------

def test_default_reason_asks_for_the_plugin_verifier(tmp_path, monkeypatch):
    monkeypatch.delenv("SPELLBOOK_VERIFIER", raising=False)
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Edit", {"file_path": "/a"})])
    assert "`coding-spellbook:verifier`" in verify_gate.decide(payload(p))["reason"]


def test_verifier_name_can_be_changed(tmp_path, monkeypatch):
    monkeypatch.setenv("SPELLBOOK_VERIFIER", "verifier")
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Edit", {"file_path": "/a"})])
    assert "Start the `verifier` sub-agent" in verify_gate.decide(payload(p))["reason"]


def test_the_configured_agent_counts_as_a_verifier_run(tmp_path, monkeypatch):
    monkeypatch.setenv("SPELLBOOK_VERIFIER", "my-checker")
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use("Agent", {"subagent_type": "My-Checker"})])
    assert verify_gate.decide(payload(p)) is None


def test_name_that_only_ends_in_verifier_does_not_count(tmp_path):
    p = write_transcript(tmp_path, [
        user_prompt(), tool_use("Edit", {"file_path": "/a"}),
        tool_use("Agent", {"subagent_type": "code-verifier"})])
    assert verify_gate.decide(payload(p))["decision"] == "block"


@pytest.mark.parametrize("value", ["off", "0", "false", "NO", " Off "])
def test_gate_can_be_turned_off(tmp_path, monkeypatch, value):
    monkeypatch.setenv("SPELLBOOK_VERIFY", value)
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Edit", {"file_path": "/a"})])
    assert verify_gate.decide(payload(p)) is None


def test_other_values_keep_the_gate_on(tmp_path, monkeypatch):
    monkeypatch.setenv("SPELLBOOK_VERIFY", "on")
    p = write_transcript(tmp_path, [user_prompt(), tool_use("Edit", {"file_path": "/a"})])
    assert verify_gate.decide(payload(p))["decision"] == "block"


if not HAVE_PYTEST:
    VerifyGateTests = pytest.make_case(
        {k: v for k, v in globals().items() if k.startswith("test_")}, "VerifyGateTests")

    def _set_up(self):  # same job as the _clean_env fixture: the user's own settings must not leak in
        self._saved = {k: os.environ.pop(k) for k in ("SPELLBOOK_VERIFY", "SPELLBOOK_VERIFIER") if k in os.environ}

    def _tear_down(self):
        os.environ.update(self._saved)

    VerifyGateTests.setUp, VerifyGateTests.tearDown = _set_up, _tear_down
