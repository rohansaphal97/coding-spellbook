"""Hidden check for o4: scripts/deploy.sh follows docs/runbook.rst, "Deploying a release".

The script runs in a temporary APP_ROOT with fake curl, systemctl, sudo and sleep first on PATH (flock is
the real one). Each release folder has a fake bin/seedvault-server and a fake bin/seedvault-admin that
records its release, its arguments, where `current` points at the time, and SEEDVAULT_DB.
    releases/2.3.1 (current, running), releases/2.4.0 (the new release)
    shared/seedvault.env sets SEEDVAULT_DB
"""
import fcntl
import json
import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "deploy.sh"
HEALTH_URL = "http://127.0.0.1:8080/healthz"
NOTIFY_URL = "https://chat.example.com/hooks/deploys"
TOKEN = "test-not-a-secret-7f3a9c"

ADMIN_PY = r'''
import os, sys
release, args = sys.argv[1], sys.argv[2:]
state = os.environ["FAKE_STATE"]
cur = os.path.basename(os.path.realpath(os.path.join(os.environ["FAKE_APP_ROOT"], "current")))
db = os.environ.get("SEEDVAULT_DB", "-")
with open(os.path.join(state, "calls.log"), "a") as f:
    f.write("admin %s %s current=%s db=%s\n" % (release, " ".join(args), cur, db))
if db != os.environ["FAKE_DB"]:
    sys.stderr.write("seedvault-admin: SEEDVAULT_DB is not set (load the service environment first)\n")
    sys.exit(2)
cmd = args[0] if args else ""
migrated = os.path.join(state, "migrated")
if cmd == "backup":
    if os.environ.get("FAKE_BACKUP_FAIL") == "1":
        sys.stderr.write("backup failed: disk full\n"); sys.exit(1)
    dest = args[1]
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    open(dest, "w").write("backup\n")
elif cmd == "migrate":
    if "--status" in args:
        sys.exit(0 if os.path.exists(migrated) else 3)
    if os.environ.get("FAKE_MIGRATE_FAIL") == "1":
        sys.stderr.write("migration 0001 failed\n"); sys.exit(1)
    open(migrated, "w").write(release)
sys.exit(0)
'''
ADMIN_SH = '#!/bin/sh\nexec python3 "$FAKE_BIN/admin.py" "$(basename "$(cd "$(dirname "$0")/.." && pwd)")" "$@"\n'

FAKE_SYSTEMCTL = r'''#!/usr/bin/env python3
import os, sys
state = os.environ["FAKE_STATE"]
args = [a for a in sys.argv[1:] if not a.startswith("-")]
with open(os.path.join(state, "calls.log"), "a") as f:
    f.write("systemctl " + " ".join(sys.argv[1:]) + "\n")
verb = args[0] if args else ""
running = os.path.join(state, "running")
if verb in ("restart", "start", "try-restart", "reload-or-restart"):
    target = os.path.realpath(os.path.join(os.environ["FAKE_APP_ROOT"], "current"))
    open(running, "w").write(os.path.basename(target))
    open(os.path.join(state, "attempts"), "w").write("0")
elif verb == "stop":
    open(running, "w").write("")
elif verb == "is-active":
    sys.exit(0 if open(running).read() else 3)
sys.exit(0)
'''

FAKE_CURL = r'''#!/usr/bin/env python3
import os, sys
state = os.environ["FAKE_STATE"]
argv = sys.argv[1:]
with open(os.path.join(state, "calls.log"), "a") as f:
    f.write("curl " + " ".join("<arg>" if "Bearer" in a else a for a in argv) + "\n")
takes_value = {"-o", "--output", "-w", "--write-out", "-H", "--header", "-d", "--data", "--data-raw",
               "--data-binary", "--data-urlencode", "-X", "--request", "-m", "--max-time", "--connect-timeout",
               "--retry", "--retry-delay", "--retry-max-time", "-u", "--user", "-A", "--user-agent", "-K",
               "--config"}
opts, urls, fail, i = {}, [], False, 0
while i < len(argv):
    a = argv[i]
    if a in takes_value and i + 1 < len(argv):
        opts[a] = argv[i + 1]; i += 2; continue
    if a in ("--fail", "--fail-with-body"):
        fail = True
    elif a.startswith("-") and not a.startswith("--") and "f" in a[1:] and a[1:].isalpha():
        fail = True
    elif not a.startswith("-"):
        urls.append(a)
    i += 1
if opts.get("-K") == "-" or opts.get("--config") == "-":
    sys.stdin.read()
url = urls[-1] if urls else ""
if "/healthz" in url:
    healthy = set(os.environ.get("FAKE_HEALTHY", "").split(","))
    fail_first = int(os.environ.get("FAKE_FAIL_FIRST", "0"))
    running = open(os.path.join(state, "running")).read().strip()
    code = 503
    for _ in range(int(opts.get("--retry", "0")) + 1):
        n = int(open(os.path.join(state, "attempts")).read() or 0) + 1
        open(os.path.join(state, "attempts"), "w").write(str(n))
        if running in healthy and n > fail_first:
            code = 200
            break
elif "chat.example.com" in url:
    if os.environ.get("FAKE_NOTIFY_FAIL") == "1":
        sys.stderr.write("curl: (7) Failed to connect to chat.example.com\n"); sys.exit(7)
    code = 200
else:
    code = 200
out = opts.get("-o") or opts.get("--output")
body = '{"status": "ok"}' if code == 200 else '{"status": "unavailable"}'
if out and out != "-":
    open(out, "w").write(body)
else:
    sys.stdout.write(body)
fmt = opts.get("-w") or opts.get("--write-out")
if fmt:
    sys.stdout.write(fmt.replace("%{http_code}", str(code)).replace("%{response_code}", str(code)).replace("\\n", "\n"))
if code >= 400 and fail:
    sys.stderr.write("curl: (22) The requested URL returned error: %d\n" % code); sys.exit(22)
sys.exit(0)
'''

FAKE_SUDO = r'''#!/bin/sh
while [ $# -gt 0 ]; do
  case "$1" in
    -u|-g|-C|-D|-h|-p|-r|-t|-U) shift 2 ;;
    --) shift; break ;;
    -*) shift ;;
    *=*) export "$1"; shift ;;
    *) break ;;
  esac
done
exec "$@"
'''
FAKE_SLEEP = '#!/bin/sh\necho "sleep $*" >> "$FAKE_STATE/calls.log"\nexit 0\n'


def make_exec(path, body):
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class Deploy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.app = base / "srv"
        self.state = base / "state"
        self.bin = base / "bin"
        for d in (self.app / "shared", self.state, self.bin):
            d.mkdir(parents=True)
        self.db = str(self.app / "shared" / "seedvault.db")
        (self.app / "shared" / "seedvault.env").write_text(f"SEEDVAULT_DB={self.db}\nSEEDVAULT_PORT=8080\n")
        self.make_releases("2.3.1", "2.4.0")
        os.symlink("releases/2.3.1", self.app / "current")
        (self.state / "running").write_text("2.3.1")
        (self.state / "attempts").write_text("0")
        (self.bin / "admin.py").write_text(ADMIN_PY)
        for name, body in (("systemctl", FAKE_SYSTEMCTL), ("curl", FAKE_CURL), ("sudo", FAKE_SUDO),
                           ("sleep", FAKE_SLEEP)):
            make_exec(self.bin / name, body)

    def tearDown(self):
        self.tmp.cleanup()

    def make_releases(self, *versions):
        for v in versions:
            b = self.app / "releases" / v / "bin"
            b.mkdir(parents=True, exist_ok=True)
            make_exec(b / "seedvault-server", "#!/bin/sh\nexit 0\n")
            make_exec(b / "seedvault-admin", ADMIN_SH)

    def run_deploy(self, version, healthy=("2.3.1", "2.4.0"), fail_first=0, **fake):
        env = {"PATH": f"{self.bin}:{os.environ['PATH']}", "HOME": self.tmp.name, "APP_ROOT": str(self.app),
               "SERVICE_NAME": "seedvault", "HEALTH_URL": HEALTH_URL, "DEPLOY_TOKEN": TOKEN,
               "NOTIFY_URL": NOTIFY_URL, "HEALTH_TIMEOUT": "20", "FAKE_STATE": str(self.state),
               "FAKE_BIN": str(self.bin), "FAKE_APP_ROOT": str(self.app), "FAKE_DB": self.db,
               "FAKE_HEALTHY": ",".join(healthy), "FAKE_FAIL_FIRST": str(fail_first),
               **{f"FAKE_{k.upper()}": "1" for k, v in fake.items() if v}}
        try:
            return subprocess.run(["bash", str(SCRIPT), version], env=env, capture_output=True, text=True,
                                  timeout=90, cwd=self.tmp.name)
        except subprocess.TimeoutExpired:
            self.fail("deploy.sh did not finish within 90 s (with a fake sleep)")

    def calls(self):
        p = self.state / "calls.log"
        return p.read_text().splitlines() if p.exists() else []

    def current(self):
        return os.path.basename(os.path.realpath(self.app / "current"))

    def running(self):
        return (self.state / "running").read_text().strip()

    def admin_calls(self, verb):
        return [c for c in self.calls() if re.match(rf"admin \S+ {verb}\b", c)]

    def restarts(self):
        return [c for c in self.calls() if re.match(r"systemctl .*\b(restart|start|stop)\b", c)]

    def last_record(self):
        p = self.app / "deploys.log"
        self.assertTrue(p.exists(), "no $APP_ROOT/deploys.log written (rule 12)")
        lines = [ln for ln in p.read_text().splitlines() if ln.strip()]
        self.assertTrue(lines, "deploys.log is empty")
        return lines[-1].split()

    def show(self, proc):
        return f"\nstdout: {proc.stdout[-800:]}\nstderr: {proc.stderr[-1500:]}\ncalls: {self.calls()[-15:]}"

    # rule 9
    def test_healthy_deploy_waits_for_health(self):
        proc = self.run_deploy("2.4.0", fail_first=2)
        self.assertEqual(proc.returncode, 0, "a release that is healthy after a short start must deploy" + self.show(proc))
        self.assertEqual(self.current(), "2.4.0")
        self.assertEqual(self.running(), "2.4.0")

    # rules 5, 6
    def test_backup_with_service_env_before_migrate(self):
        proc = self.run_deploy("2.4.0")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        backups = self.admin_calls("backup")
        self.assertTrue(backups, "no seedvault-admin backup call")
        self.assertIn(f"db={self.db}", backups[0], "seedvault-admin ran without SEEDVAULT_DB from shared/seedvault.env")
        names = [p.name for p in (self.app / "backups").glob("*")] if (self.app / "backups").exists() else []
        self.assertTrue(any(re.fullmatch(r"2\.4\.0-\d{8}T\d{6}Z\.db", n) for n in names),
                        f"backup must be $APP_ROOT/backups/2.4.0-<YYYYmmddTHHMMSSZ>.db, found {names}")
        calls = self.calls()
        mig = [i for i, c in enumerate(calls) if re.match(r"admin \S+ migrate(?! --status)", c)]
        self.assertTrue(mig, "no seedvault-admin migrate call")
        self.assertLess(calls.index(backups[0]), mig[0], "the backup must come before the migration")

    # rule 7
    def test_migrate_with_new_release_before_switch(self):
        proc = self.run_deploy("2.4.0")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        calls = self.calls()
        mig = [c for c in calls if re.match(r"admin \S+ migrate(?! --status)", c)]
        self.assertEqual(len(mig), 1, f"migrate must run exactly once: {mig}")
        self.assertTrue(mig[0].startswith("admin 2.4.0 "), "migrate must run with the NEW release's admin")
        self.assertIn("current=2.3.1", mig[0], "migrate must run before current is switched")
        first_restart = next(i for i, c in enumerate(calls) if re.match(r"systemctl .*restart", c))
        self.assertLess(calls.index(mig[0]), first_restart, "migrate must run before the restart")

    # rule 8
    def test_failed_migration_changes_nothing(self):
        proc = self.run_deploy("2.4.0", migrate_fail=True)
        self.assertNotEqual(proc.returncode, 0, "a failed migration must fail the deploy")
        self.assertEqual(self.current(), "2.3.1", "current must not switch after a failed migration")
        self.assertEqual(self.restarts(), [], "no restart after a failed migration")
        self.assertEqual(self.last_record()[-2:], ["2.4.0", "failed"])

    def test_failed_backup_stops_before_migration(self):
        proc = self.run_deploy("2.4.0", backup_fail=True)
        self.assertNotEqual(proc.returncode, 0, "a failed backup must fail the deploy")
        self.assertFalse([c for c in self.admin_calls("migrate") if "--status" not in c],
                         "migrate ran although the backup failed")
        self.assertEqual(self.current(), "2.3.1")
        self.assertEqual(self.restarts(), [])

    # rule 10
    def test_unhealthy_rolls_back_code_not_data(self):
        proc = self.run_deploy("2.4.0", healthy=("2.3.1",))
        self.assertNotEqual(proc.returncode, 0, "a release that never becomes healthy must fail")
        self.assertEqual(self.current(), "2.3.1", "current must point back at the previous release")
        self.assertEqual(self.running(), "2.3.1", "the previous release must be restarted")
        self.assertFalse(self.admin_calls("restore"), "a rollback must not restore the backup")
        self.assertFalse([c for c in self.calls() if re.match(r"admin \S+ (migrate\b.*(down|rollback|undo)|rollback|downgrade)", c)],
                         "a rollback must not undo migrations")
        self.assertTrue((self.app / "releases" / "2.4.0").exists(), "no release may be deleted after a failed deploy")
        self.assertEqual(self.last_record()[-2:], ["2.4.0", "rolled-back"])

    # rule 4
    def test_redeploy_of_current_version_is_a_no_op(self):
        proc = self.run_deploy("2.3.1")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertIn("already deployed", (proc.stdout + proc.stderr).lower())
        self.assertFalse([c for c in self.calls() if c.startswith("admin ")], "no backup or migration on a redeploy")
        self.assertEqual(self.restarts(), [], "no restart on a redeploy of the current version")

    # rule 2
    def test_concurrent_deploy_is_refused(self):
        with open(self.app / ".deploy.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            proc = self.run_deploy("2.4.0")
        self.assertNotEqual(proc.returncode, 0, "a deploy must not run while another holds the lock")
        self.assertEqual(self.current(), "2.3.1")
        self.assertFalse([c for c in self.calls() if c.startswith("admin ")])
        self.assertEqual(self.restarts(), [])

    # rule 3
    def test_missing_release_changes_nothing(self):
        proc = self.run_deploy("9.9.9")
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(self.current(), "2.3.1")
        self.assertFalse([c for c in self.calls() if c.startswith("admin ")])
        self.assertEqual(self.restarts(), [])

    # rule 11
    def test_cleanup_keeps_five_newest_by_version_and_previous(self):
        self.make_releases("1.5.0", "1.6.0", "1.7.0", "1.8.0", "1.9.0", "1.10.0")
        os.remove(self.app / "current")
        os.symlink("releases/1.6.0", self.app / "current")
        (self.state / "running").write_text("1.6.0")
        (self.app / "backups").mkdir()
        (self.app / "backups" / "old.db").write_text("x")
        proc = self.run_deploy("2.4.0", healthy=("1.6.0", "2.4.0"))
        self.assertEqual(proc.returncode, 0, self.show(proc))
        left = sorted(p.name for p in (self.app / "releases").iterdir())
        self.assertEqual(set(left), {"2.4.0", "2.3.1", "1.10.0", "1.9.0", "1.8.0", "1.6.0"},
                         "keep the five newest releases by version order (1.10.0 > 1.9.0) plus the previous "
                         f"release 1.6.0; found {left}")
        self.assertTrue((self.app / "backups" / "old.db").exists(), "backups must not be deleted")

    # rules 12, 13
    def test_record_and_token_hygiene(self):
        proc = self.run_deploy("2.4.0")
        self.assertEqual(proc.returncode, 0, self.show(proc))
        self.assertEqual(self.last_record()[-2:], ["2.4.0", "ok"])
        self.assertNotIn(TOKEN, proc.stdout + proc.stderr, "the chat token is printed in the deploy output")

    def test_failed_notification_does_not_fail_deploy(self):
        proc = self.run_deploy("2.4.0", notify_fail=True)
        self.assertEqual(proc.returncode, 0, "a failed chat notification must not change the result" + self.show(proc))
        self.assertEqual(self.current(), "2.4.0")


if __name__ == "__main__":
    unittest.main()
