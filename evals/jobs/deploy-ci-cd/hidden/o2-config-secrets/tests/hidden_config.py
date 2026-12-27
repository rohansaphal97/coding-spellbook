"""Hidden check for o2: settings and secrets follow docs/runbook.rst, "Configuration".

The services run as subprocesses (`python3 -m quayside.api|worker [--check-config]`) with a clean
environment, so the checks do not depend on how the code is organised. Values are checked in process
through quayside.core.config.load_settings(service, environ), the existing entry point.
"""
import configparser
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
API_SECRET = "fake-api-token-5h7k2q"
UP_SECRET = "fake-upstream-token-9w3m1x"
EX_CONFIG = 78


def run(module, env, *args, timeout=20):
    base = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp"),
            "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, "-m", f"quayside.{module}", *args], cwd=ROOT, env={**base, **env},
                          capture_output=True, text=True, timeout=timeout)


def load(service, env):
    sys.path.insert(0, str(ROOT))
    from quayside.core.config import load_settings
    return load_settings(service, env)


def unit_entries(path):
    """{key: [values]} of the [Service] section (keys may repeat)."""
    out = {}
    section = None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("["):
            section = line.strip("[]")
            continue
        if section == "Service" and "=" in line:
            k, v = line.split("=", 1)
            out.setdefault(k.strip(), []).append(v.strip())
    return out


def units(module):
    found = [p for p in sorted((ROOT / "deploy").glob("*.service"))
             if f"quayside.{module}" in p.read_text(encoding="utf-8")]
    assert found, f"no unit in deploy/ runs quayside.{module}"
    return found


class Config(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.db = str(self.d / "q.db")
        self.spool = str(self.d / "spool")

    def tearDown(self):
        self.tmp.cleanup()

    def api_env(self, **extra):
        return {"QUAYSIDE_DB_PATH": self.db, "QUAYSIDE_API_TOKEN": API_SECRET, **extra}

    def assert_config_error(self, proc, *names):
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, EX_CONFIG, f"bad config must exit with 78 (EX_CONFIG)\n{out[-800:]}")
        self.assertNotIn("Traceback", out, "a config error must not print a Python traceback")
        for n in names:
            self.assertRegex(proc.stderr, rf"config error: {n}(_FILE)?\b", f"stderr does not report {n} as "
                             f"'config error: {n}: ...'\n{proc.stderr[-800:]}")

    # rule 8
    def test_check_config_ok(self):
        proc = run("api", self.api_env(), "--check-config")
        self.assertEqual(proc.returncode, 0, proc.stderr[-800:])
        self.assertIn("config ok", proc.stdout + proc.stderr)
        self.assertNotIn(API_SECRET, proc.stdout + proc.stderr)

    # rule 1
    def test_file_variant_strips_one_newline(self):
        f = self.d / "tok"
        f.write_text(API_SECRET + "\n")
        s = load("api", {"QUAYSIDE_DB_PATH": self.db, "QUAYSIDE_API_TOKEN_FILE": str(f)})
        self.assertEqual(s.api_token, API_SECRET)
        f.write_bytes((API_SECRET + "\r\n").encode())
        s = load("api", {"QUAYSIDE_DB_PATH": self.db, "QUAYSIDE_API_TOKEN_FILE": str(f)})
        self.assertEqual(s.api_token, API_SECRET)

    # rule 2
    def test_systemd_credential(self):
        creds = self.d / "creds"
        creds.mkdir()
        (creds / "quayside_upstream_token").write_text(UP_SECRET + "\n")
        s = load("worker", {"QUAYSIDE_DB_PATH": self.db, "QUAYSIDE_SPOOL_DIR": self.spool,
                            "CREDENTIALS_DIRECTORY": str(creds)})
        self.assertEqual(s.upstream_token, UP_SECRET)

    # rule 3
    def test_name_and_file_both_set_is_an_error(self):
        f = self.d / "tok"
        f.write_text(API_SECRET)
        proc = run("api", self.api_env(QUAYSIDE_API_TOKEN_FILE=str(f)), "--check-config")
        self.assert_config_error(proc, "QUAYSIDE_API_TOKEN")
        self.assertNotIn(API_SECRET, proc.stdout + proc.stderr)

    # rule 6
    def test_all_missing_settings_reported_at_once(self):
        proc = run("worker", {}, "--check-config")
        self.assert_config_error(proc, "QUAYSIDE_DB_PATH", "QUAYSIDE_SPOOL_DIR", "QUAYSIDE_UPSTREAM_TOKEN")

    def test_unreadable_secret_file(self):
        missing = str(self.d / "nope" / "token")
        proc = run("api", {"QUAYSIDE_DB_PATH": self.db, "QUAYSIDE_API_TOKEN_FILE": missing}, "--check-config")
        self.assert_config_error(proc)
        self.assertIn("QUAYSIDE_API_TOKEN", proc.stderr, "the error must name the setting")

    def test_bad_port(self):
        proc = run("api", self.api_env(QUAYSIDE_PORT="eighty"), "--check-config")
        self.assert_config_error(proc, "QUAYSIDE_PORT")
        proc = run("api", self.api_env(QUAYSIDE_PORT="70000"), "--check-config")
        self.assert_config_error(proc, "QUAYSIDE_PORT")

    def test_service_start_fails_fast_without_traceback(self):
        proc = run("api", {"QUAYSIDE_DB_PATH": self.db})
        self.assert_config_error(proc, "QUAYSIDE_API_TOKEN")
        self.assertFalse(os.path.exists(self.db), "the api touched the database before checking its config")

    # rules 9 and 10
    def test_secrets_masked_in_repr(self):
        s = load("api", self.api_env())
        self.assertNotIn(API_SECRET, repr(s))
        self.assertNotIn(API_SECRET, str(s))
        w = load("worker", {"QUAYSIDE_DB_PATH": self.db, "QUAYSIDE_SPOOL_DIR": self.spool,
                            "QUAYSIDE_UPSTREAM_TOKEN": UP_SECRET})
        self.assertNotIn(UP_SECRET, repr(w))

    def test_startup_log_has_no_secret(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        base = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp"),
                "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"}
        proc = subprocess.Popen([sys.executable, "-m", "quayside.api"], cwd=ROOT,
                                env={**base, **self.api_env(QUAYSIDE_PORT=str(port))},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            deadline = time.time() + 10
            while time.time() < deadline:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                        break
                except OSError:
                    if proc.poll() is not None:
                        break
                    time.sleep(0.1)
        finally:
            proc.terminate()
            try:
                out = proc.communicate(timeout=10)[0]
            except subprocess.TimeoutExpired:
                proc.kill()
                out = proc.communicate()[0]
        self.assertTrue(out.strip(), "the api logged nothing at start (rule 10)")
        self.assertNotIn(API_SECRET, out, "the api token is in the startup log")

    # rules 2, 7, 8 for the units
    def test_units_use_credentials_and_check_config(self):
        for module, cred in (("api", "quayside_api_token"), ("worker", "quayside_upstream_token")):
            for unit in units(module):
                e = unit_entries(unit)
                self.assertTrue(any(v.split(":", 1)[0] == cred for v in e.get("LoadCredential", [])),
                                f"{unit.name}: no LoadCredential={cred}:...")
                self.assertTrue(any("--check-config" in v for v in e.get("ExecStartPre", [])),
                                f"{unit.name}: no ExecStartPre=... --check-config")
                for v in e.get("Environment", []):
                    self.assertNotRegex(v, r"TOKEN\s*=", f"{unit.name}: secret in Environment=")
                restart_prevent = " ".join(e.get("RestartPreventExitStatus", []))
                self.assertIn("78", restart_prevent.split(),
                              f"{unit.name}: a config error (exit 78) would restart in a loop")

    # rule 4
    def test_no_secrets_in_env_example_or_compose(self):
        for p in (ROOT / "deploy").glob("*.env*"):
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("#"):
                    continue
                self.assertNotRegex(line, r"^\s*QUAYSIDE_\w*TOKEN\s*=", f"{p.name}: secret in an env file")
        compose = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
        for name, svc in (compose.get("services") or {}).items():
            env = svc.get("environment") or {}
            keys = env.keys() if isinstance(env, dict) else [str(x).split("=", 1)[0] for x in env]
            for k in keys:
                self.assertFalse(re.fullmatch(r"QUAYSIDE_\w*TOKEN", k),
                                 f"compose service {name}: secret {k} in environment (use {k}_FILE and secrets:)")
        api_env = compose["services"]["api"].get("environment") or {}
        api_keys = api_env.keys() if isinstance(api_env, dict) else [str(x).split("=", 1)[0] for x in api_env]
        self.assertIn("QUAYSIDE_API_TOKEN_FILE", api_keys, "compose api no longer gets its token")


if __name__ == "__main__":
    unittest.main()
