"""Tests for scripts/build.py. Each test builds a small fake repo and a fake upstream source in a temp folder."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build  # noqa: E402

HOOKS = {"$schema": "x", "hooks": {
    "PreToolUse": [{"matcher": "Bash", "description": "keep me", "hooks": [{"type": "command", "command": "a"}]},
                   {"matcher": "Bash", "description": "drop me", "hooks": [{"type": "command", "command": "b"}]}],
    "Stop": [{"matcher": "*", "description": "drop too", "hooks": [{"type": "command", "command": "c"}]}]}}


class BuildTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo, self.cache = root / "repo", root / "cache"
        src = self.cache / "up"
        (src / "skills" / "s1" / "scripts").mkdir(parents=True)
        (src / "skills" / "s1" / "SKILL.md").write_text("---\nname: s1\n---\nskill body\n")
        (src / "skills" / "s1" / "scripts" / "run.sh").write_text("echo hi\n")
        (src / "skills" / "s1" / "scripts" / "run.sh").chmod(0o755)
        (src / "skills" / "s1" / "scripts" / "bad.sh").write_text("rm -rf /\n")
        (src / "agents").mkdir()
        (src / "agents" / "a.md").write_text("---\nname: a\n---\nagent body\n")
        (src / "hooks").mkdir()
        (src / "hooks" / "hooks.json").write_text(json.dumps(HOOKS))
        (src / "LICENSE").write_text("MIT License\nCopyright upstream\n")
        git = ["git", "-C", str(src), "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", "init", "-q", str(src)], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-qm", "x"], check=True)
        self.commit = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        (self.repo / "catalog").mkdir(parents=True)
        (self.repo / ".claude-plugin").mkdir()
        (self.repo / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "t", "version": "0.1.0"}))
        self.items = [
            {"id": "up:skill:s1", "source": "up", "kind": "skill", "upstream": "skills/s1/", "dest": "skills/s1/",
             "changed": True, "exclude_files": ["skills/s1/scripts/bad.sh"]},
            {"id": "persona:x", "source": "up", "kind": "agent", "upstream": "agents/a.md",
             "upstream_extra": ["skills/s1/SKILL.md"], "dest": "agents/persona-x.md", "build": "persona",
             "changed": True, "persona": {"model": "haiku", "access": "read"}},
            {"id": "up:hooks", "source": "up", "kind": "hooks", "upstream": "hooks/hooks.json",
             "dest": "hooks/hooks.json", "build": "hooks", "changed": True,
             "keep_hooks": [{"event": "PreToolUse", "description": "keep me"}]},
            {"id": "own:hook:g", "source": "own", "kind": "hook", "upstream": None, "dest": "hooks/g.py",
             "pending": "later", "register_hook": {"event": "Stop", "command": "python3 g.py",
                                                   "description": "own hook"}},
        ]
        self.write_catalog()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_catalog(self, commit: str | None = None) -> None:
        sources = {"up": {"url": "https://example.com/up", "commit": commit or self.commit, "license": "MIT",
                          "license_file": "LICENSE", "root": ""}}
        (self.repo / "catalog" / "sources.yaml").write_text(yaml.safe_dump({"sources": sources}))
        (self.repo / "catalog" / "manifest.yaml").write_text(yaml.safe_dump({"items": self.items}))

    def run_build(self, *extra: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            code = build.main(["--repo", str(self.repo), "--cache", str(self.cache), *extra])
        return code, out.getvalue()

    def test_build_then_check_is_clean(self) -> None:
        (self.repo / ".claude-plugin" / "plugin.json").write_text(json.dumps(
            {"name": "t", "version": "0.1.0", "skills": ["./skills/"], "commands": ["./commands/"]}))
        self.assertEqual(self.run_build()[0], 0)
        code, out = self.run_build("--check")
        self.assertEqual(code, 0, out)
        r = self.repo
        self.assertEqual((r / "skills/s1/SKILL.md").read_text(), "---\nname: s1\n---\nskill body\n")
        self.assertTrue(os.access(r / "skills/s1/scripts/run.sh", os.X_OK))
        self.assertFalse((r / "skills/s1/scripts/bad.sh").exists())
        self.assertIn("Copyright upstream", (r / "NOTICE").read_text())
        meta = json.loads((r / ".claude-plugin/plugin.json").read_text())
        self.assertEqual(meta["agents"], ["./agents/persona-x.md"])
        self.assertNotIn("skills", meta)
        self.assertNotIn("commands", meta)

    def test_check_finds_edits_strays_and_mode(self) -> None:
        self.run_build()
        (self.repo / "skills/s1/SKILL.md").write_text("edited\n")
        (self.repo / "skills/stray.md").write_text("x\n")
        (self.repo / "skills/s1/scripts/run.sh").chmod(0o644)
        code, out = self.run_build("--check")
        self.assertEqual(code, 1)
        self.assertIn("content differs: skills/s1/SKILL.md", out)
        self.assertIn("not in the manifest: skills/stray.md", out)
        self.assertIn("executable bit differs: skills/s1/scripts/run.sh", out)

    def test_python_cache_files_are_ignored(self) -> None:
        self.run_build()
        (self.repo / "hooks/__pycache__").mkdir()
        (self.repo / "hooks/__pycache__/g.cpython-312.pyc").write_bytes(b"x")
        self.assertEqual(self.run_build("--check")[0], 0)
        self.assertEqual(self.run_build()[0], 0)

    def test_wrong_pin_is_refused(self) -> None:
        self.write_catalog(commit="0" * 40)
        self.assertEqual(self.run_build()[0], 1)

    def test_symlink_in_upstream_is_refused(self) -> None:
        (self.cache / "up" / "skills" / "s1" / "link").symlink_to("/etc/passwd")
        git = ["git", "-C", str(self.cache / "up"), "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-qm", "link"], check=True)
        self.write_catalog(subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip())
        self.assertEqual(self.run_build()[0], 1)
        self.assertFalse((self.repo / "skills/s1").exists())

    def test_dirty_cache_is_refused(self) -> None:
        (self.cache / "up" / "skills" / "s1" / "extra.md").write_text("not at the pinned commit\n")
        self.assertEqual(self.run_build()[0], 1)

    def test_stray_file_needs_prune(self) -> None:
        self.run_build()
        (self.repo / "skills/mine.md").write_text("user work\n")
        self.assertEqual(self.run_build()[0], 1)
        self.assertTrue((self.repo / "skills/mine.md").exists())
        self.assertEqual(self.run_build("--prune")[0], 0)
        self.assertFalse((self.repo / "skills/mine.md").exists())

    def test_bad_fetch_url_is_refused(self) -> None:
        empty = Path(self.tmp.name) / "empty-cache"
        for url in ("file:///etc", "http://github.com/a/b", "https://evil.example/a/b", "-u/x"):
            with self.assertRaisesRegex(build.BuildError, "url must be"):
                build.fetch(empty, {"up": {"url": url, "commit": self.commit}})
        self.assertFalse(empty.exists())

    def test_ignored_file_in_cache_is_refused(self) -> None:
        (self.cache / "up" / ".gitignore").write_text("*.log\n")
        git = ["git", "-C", str(self.cache / "up"), "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-qm", "ignore"], check=True)
        self.write_catalog(subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip())
        self.assertEqual(self.run_build()[0], 0)
        (self.cache / "up" / "skills" / "s1" / "x.log").write_text("ignored but present\n")
        self.assertEqual(self.run_build()[0], 1)

    def test_unsafe_dest_is_refused(self) -> None:
        self.items[0]["dest"] = "../outside/"
        self.write_catalog()
        self.assertEqual(self.run_build()[0], 1)
        self.assertFalse((Path(self.tmp.name) / "outside").exists())

    def test_persona_joins_bodies_without_front_matter(self) -> None:
        self.run_build()
        text = (self.repo / "agents/persona-x.md").read_text()
        self.assertTrue(text.startswith("---\nname: persona-x\n"))
        self.assertIn("tools: Read, Grep, Glob, WebFetch, WebSearch\nmodel: haiku\n", text)
        self.assertTrue(text.endswith("agent body\n\nskill body\n"))
        self.assertNotIn("name: a\n", text)

    def test_read_only_persona_asks_for_the_diff(self) -> None:
        self.items.append({"id": "persona:y", "source": "up", "kind": "agent", "upstream": "agents/a.md",
                           "dest": "agents/persona-y.md", "build": "persona", "changed": True,
                           "persona": {"model": "haiku", "access": "edit"}})
        self.write_catalog()
        self.run_build()
        text = (self.repo / "agents/persona-x.md").read_text()
        description = next(l for l in text.splitlines() if l.startswith("description:"))
        self.assertIn("diff", description)          # the main session reads this when it delegates
        self.assertIn("cannot run commands", text)  # the persona knows why git fails
        self.assertNotIn("cannot run commands", (self.repo / "agents/persona-y.md").read_text())

    def test_hooks_keep_only_listed_and_skip_pending_registration(self) -> None:
        self.run_build()
        hooks = json.loads((self.repo / "hooks/hooks.json").read_text())["hooks"]
        self.assertEqual(list(hooks), ["PreToolUse"])
        self.assertEqual([h["description"] for h in hooks["PreToolUse"]], ["keep me"])

    def test_registered_hook_is_added_when_not_pending(self) -> None:
        del self.items[3]["pending"]
        self.write_catalog()
        (self.repo / "hooks").mkdir()
        (self.repo / "hooks/g.py").write_text("print()\n")
        self.assertEqual(self.run_build()[0], 0)
        hooks = json.loads((self.repo / "hooks/hooks.json").read_text())["hooks"]
        self.assertEqual(hooks["Stop"][0]["hooks"][0]["command"], "python3 g.py")
        self.assertEqual(self.run_build("--check")[0], 0)

    def test_registration_waits_for_needed_items(self) -> None:
        del self.items[3]["pending"]
        self.items[3]["register_hook"]["needs"] = ["own:agent:v"]
        self.items.append({"id": "own:agent:v", "source": "own", "kind": "agent", "upstream": None,
                           "dest": "agents/v.md", "pending": "later"})
        self.write_catalog()
        (self.repo / "hooks").mkdir()
        (self.repo / "hooks/g.py").write_text("print()\n")
        self.assertEqual(self.run_build()[0], 0)
        hooks = json.loads((self.repo / "hooks/hooks.json").read_text())["hooks"]
        self.assertNotIn("Stop", hooks)

    def test_unknown_keep_hook_is_refused(self) -> None:
        self.items[2]["keep_hooks"] = [{"event": "PreToolUse", "description": "not there"}]
        self.write_catalog()
        self.assertEqual(self.run_build()[0], 1)

    def test_pending_rules(self) -> None:
        code, out = self.run_build()
        self.assertEqual(code, 0)
        self.assertIn("pending: own:hook:g", out)
        (self.repo / "hooks/g.py").write_text("print()\n")
        self.assertEqual(self.run_build()[0], 1)  # written but still marked pending
        (self.repo / "hooks/g.py").unlink()
        (self.repo / ".claude-plugin/plugin.json").write_text(json.dumps({"name": "t", "version": "1.0.0"}))
        self.assertEqual(self.run_build()[0], 1)  # pending is not allowed in a release


if __name__ == "__main__":
    unittest.main()
