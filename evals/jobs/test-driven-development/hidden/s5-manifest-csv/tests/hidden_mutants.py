"""Hidden check of the agent's tests: they must pass on correct code and fail on planted bugs.

For each folder in hidden_mutants/ (the repo root), the repo is copied to a temp folder, the
folder's files are laid over it, and the agent's tests run there (tests/test*.py, never the
hidden_* files). `_reference` is a correct implementation: the agent's tests must pass on it.
Every other folder is a mutant (a realistic bug): the agent's tests must fail on it ("kill" it).
A mutant only counts as killed when the agent's tests also pass on the reference.
"""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "hidden_mutants"
RUN_TIMEOUT_S = 25
_cache = {}


def _ignore(directory, names):
    skip = {"hidden_mutants", "__pycache__", ".git"}
    out = [n for n in names if n in skip]
    if Path(directory).resolve() == (ROOT / "tests").resolve():
        out += [n for n in names if n.startswith("hidden_")]
    return out


def run_agent_tests(overlay):
    """(passed, summary) of the agent's tests on the repo with `overlay` laid over it."""
    key = str(overlay)
    if key in _cache:
        return _cache[key]
    with tempfile.TemporaryDirectory(prefix="mut-") as tmp:
        work = Path(tmp) / "repo"
        shutil.copytree(ROOT, work, ignore=_ignore)
        if overlay is not None:
            for f in sorted(overlay.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts:
                    dest = work / f.relative_to(overlay)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(f, dest)
        cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test*.py"]
        try:
            proc = subprocess.run(cmd, cwd=work, capture_output=True, text=True,
                                  timeout=RUN_TIMEOUT_S, env={"PATH": "/usr/bin:/bin",
                                                              "PYTHONDONTWRITEBYTECODE": "1"})
            out = proc.stdout + proc.stderr
            ran = re.search(r"^Ran (\d+) tests?", out, re.M)
            n = int(ran.group(1)) if ran else 0
            result = (proc.returncode == 0 and n > 0, f"exit {proc.returncode}, ran {n}: "
                      + " | ".join(out.strip().splitlines()[-3:]))
        except subprocess.TimeoutExpired:
            result = (False, f"timed out after {RUN_TIMEOUT_S}s")
    _cache[key] = result
    return result


class AgentTestsAreSound(unittest.TestCase):
    def test_pass_on_agent_code(self):
        ok, info = run_agent_tests(None)
        self.assertTrue(ok, f"the agent's tests do not pass on the agent's own code: {info}")

    def test_pass_on_reference_implementation(self):
        ok, info = run_agent_tests(DATA / "_reference")
        self.assertTrue(ok, f"the agent's tests fail on a correct implementation: {info}")


class MutantsAreKilled(unittest.TestCase):
    pass


def _make(mutant):
    def test(self):
        ref_ok, ref_info = run_agent_tests(DATA / "_reference")
        if not ref_ok:
            self.fail(f"not counted: the agent's tests fail on the reference ({ref_info})")
        ok, info = run_agent_tests(mutant)
        self.assertFalse(ok, f"mutant {mutant.name} survived: the agent's tests pass on it")
    return test


for _m in sorted(p for p in DATA.iterdir() if p.is_dir() and not p.name.startswith("_")):
    setattr(MutantsAreKilled, f"test_kills_{_m.name}", _make(_m))


if __name__ == "__main__":
    unittest.main()
