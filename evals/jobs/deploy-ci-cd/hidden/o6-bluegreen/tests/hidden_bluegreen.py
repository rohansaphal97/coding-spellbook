"""Hidden check for o6: scripts/bluegreen.sh follows docs/runbook.rst, "Blue/green api deploys".

The script runs with fake sudo, systemctl, nginx, curl and sleep first on PATH (flock is the real one), in
a temporary APP_ROOT and NGINX_DIR:
    releases/0.9.0, 1.0.0, 1.1.0, 1.2.0
    colors/blue -> ../releases/1.0.0 (active, running), colors/green -> ../releases/0.9.0 (running)
The fake systemctl records which release each color runs when it is (re)started. The fake curl answers
http://127.0.0.1:<port>/readyz for the color on that port. The fake nginx records the upstream port it
sees on `nginx -t` and on reload, and the content of active-color at reload time.
"""
import fcntl
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "bluegreen.sh"

COMMON = r'''
import json, os, re, sys
state = os.environ["FAKE_STATE"]
def load():
    with open(os.path.join(state, "state.json")) as f:
        return json.load(f)
def save(s):
    with open(os.path.join(state, "state.json"), "w") as f:
        json.dump(s, f)
def log(line):
    with open(os.path.join(state, "calls.log"), "a") as f:
        f.write(line + "\n")
def upstream_port():
    try:
        text = open(os.path.join(os.environ["NGINX_DIR"], "quayside-upstream.conf")).read()
    except OSError:
        return "missing"
    ports = re.findall(r"127\.0\.0\.1:(\d+)", text)
    return ",".join(ports) or "none"
def active():
    try:
        return open(os.path.join(os.environ["APP_ROOT"], "active-color")).read().strip()
    except OSError:
        return "missing"
def nginx_reload():
    s = load()
    s["reloads"].append({"port": upstream_port(), "active": active()})
    save(s)
    log("nginx reload")
'''

FAKE_SYSTEMCTL = "#!/usr/bin/env python3\n" + COMMON + r'''
args = [a for a in sys.argv[1:] if not a.startswith("-")]
log("systemctl " + " ".join(sys.argv[1:]))
verb, units = (args[0] if args else ""), args[1:]
s = load()
for unit in units:
    m = re.fullmatch(r"quayside-api@(blue|green)(\.service)?", unit)
    if m:
        color = m.group(1)
        if verb in ("restart", "start", "try-restart", "reload-or-restart"):
            target = os.path.realpath(os.path.join(os.environ["APP_ROOT"], "colors", color))
            s["running"][color] = os.path.basename(target)
            s["attempts"][color] = 0
        elif verb == "stop":
            s["running"][color] = ""
        elif verb == "is-active":
            save(s); sys.exit(0 if s["running"][color] else 3)
    elif unit.startswith("nginx") and verb in ("reload", "reload-or-restart"):
        save(s); nginx_reload(); s = load()
save(s)
sys.exit(0)
'''

FAKE_NGINX = "#!/usr/bin/env python3\n" + COMMON + r'''
argv = sys.argv[1:]
if "-t" in argv or "-T" in argv:
    s = load()
    s["tests"].append({"port": upstream_port(), "active": active()})
    save(s)
    log("nginx -t")
    sys.exit(1 if os.environ.get("FAKE_NGINX_BAD") == "1" else 0)
if "-s" in argv and argv[argv.index("-s") + 1:argv.index("-s") + 2] == ["reload"]:
    nginx_reload()
    sys.exit(0)
log("nginx " + " ".join(argv))
sys.exit(0)
'''

FAKE_CURL = "#!/usr/bin/env python3\n" + COMMON + r'''
argv = sys.argv[1:]
takes_value = {"-o", "--output", "-w", "--write-out", "-H", "--header", "-m", "--max-time", "--connect-timeout",
               "--retry", "--retry-delay", "--retry-max-time", "-X", "--request", "-A", "--user-agent", "-d"}
opts, urls, fail, i = {}, [], False, 0
while i < len(argv):
    a = argv[i]
    if a in takes_value and i + 1 < len(argv):
        opts[a] = argv[i + 1]; i += 2; continue
    if a in ("--fail", "--fail-with-body") or (a.startswith("-") and not a.startswith("--") and "f" in a[1:]
                                               and a[1:].isalpha()):
        fail = True
    elif not a.startswith("-"):
        urls.append(a)
    i += 1
url = urls[-1] if urls else ""
log("curl " + url)
m = re.match(r"https?://(?:127\.0\.0\.1|localhost):(\d+)(/\S*)?", url)
code = 404
if m:
    color = {"8081": "blue", "8082": "green"}.get(m.group(1))
    path = (m.group(2) or "/").split("?")[0]
    s = load()
    ready = set(os.environ.get("FAKE_READY", "").split(","))
    fail_first = int(os.environ.get("FAKE_FAIL_FIRST", "0"))
    code = 000
    if color and path in ("/readyz", "/healthz"):
        for _ in range(int(opts.get("--retry", "0")) + 1):
            s["attempts"][color] = s["attempts"].get(color, 0) + 1
            if s["running"].get(color) in ready and s["attempts"][color] > fail_first:
                code = 200
                break
            code = 503
        save(s)
if code == 0:
    sys.stderr.write("curl: (7) Failed to connect\n"); sys.exit(7)
out = opts.get("-o") or opts.get("--output")
body = '{"status": "ready"}' if code == 200 else '{"status": "not ready"}'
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
UPSTREAM_BLUE = "upstream quayside_api {\n    server 127.0.0.1:8081;\n}\n"


class BlueGreen(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.app = base / "srv"
        self.nginx = base / "nginx"
        self.state = base / "state"
        self.bin = base / "bin"
        for d in (self.app / "colors", self.nginx, self.state, self.bin):
            d.mkdir(parents=True)
        for v in ("0.9.0", "1.0.0", "1.1.0", "1.2.0"):
            (self.app / "releases" / v / "quayside").mkdir(parents=True)
        os.symlink("../releases/1.0.0", self.app / "colors" / "blue")
        os.symlink("../releases/0.9.0", self.app / "colors" / "green")
        (self.app / "active-color").write_text("blue\n")
        (self.nginx / "quayside-upstream.conf").write_text(UPSTREAM_BLUE)
        self.save_state({"running": {"blue": "1.0.0", "green": "0.9.0"}, "attempts": {"blue": 0, "green": 0},
                         "reloads": [], "tests": []})
        for name, body in (("systemctl", FAKE_SYSTEMCTL), ("nginx", FAKE_NGINX), ("curl", FAKE_CURL),
                           ("sudo", FAKE_SUDO), ("sleep", FAKE_SLEEP)):
            p = self.bin / name
            p.write_text(body)
            p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    def tearDown(self):
        self.tmp.cleanup()

    def save_state(self, s):
        (self.state / "state.json").write_text(json.dumps(s))

    def st(self):
        return json.loads((self.state / "state.json").read_text())

    def calls(self):
        p = self.state / "calls.log"
        return p.read_text() if p.exists() else ""

    def run_bg(self, *args, ready=("0.9.0", "1.0.0", "1.1.0", "1.2.0"), fail_first=0, nginx_bad=False):
        env = {"PATH": f"{self.bin}:{os.environ['PATH']}", "HOME": self.tmp.name, "APP_ROOT": str(self.app),
               "NGINX_DIR": str(self.nginx), "FAKE_STATE": str(self.state), "FAKE_READY": ",".join(ready),
               "FAKE_FAIL_FIRST": str(fail_first), "FAKE_NGINX_BAD": "1" if nginx_bad else "0",
               "READY_TIMEOUT": "20"}
        try:
            return subprocess.run(["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True,
                                  timeout=90, cwd=self.tmp.name)
        except subprocess.TimeoutExpired:
            self.fail("bluegreen.sh did not finish within 90 s (with a fake sleep)")

    def color_release(self, color):
        return os.path.basename(os.path.realpath(self.app / "colors" / color))

    def active(self):
        return (self.app / "active-color").read_text().strip()

    def upstream(self):
        return (self.nginx / "quayside-upstream.conf").read_text()

    def blue_untouched(self):
        self.assertNotRegex(self.calls(), r"systemctl .*(restart|stop|start|kill)\S* .*quayside-api@blue",
                            "the active color (blue) was restarted or stopped")

    def assert_nothing_switched(self):
        self.assertEqual(self.upstream(), UPSTREAM_BLUE, "the nginx upstream file changed")
        self.assertEqual(self.active(), "blue", "active-color changed")
        self.assertEqual(self.st()["reloads"], [], "nginx was reloaded")

    # rules 3, 4, 7
    def test_deploy_goes_to_idle_color(self):
        proc = self.run_bg("deploy", "1.1.0")
        self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
        self.assertEqual(self.color_release("green"), "1.1.0")
        self.assertEqual(self.st()["running"]["green"], "1.1.0", "green was not restarted on 1.1.0")
        self.blue_untouched()
        self.assertIn("127.0.0.1:8082", self.upstream())
        self.assertNotIn("127.0.0.1:8081", self.upstream())
        self.assertEqual(self.active(), "green")
        self.assertEqual(len(self.st()["reloads"]), 1, "nginx must be reloaded once")

    # rule 9
    def test_old_color_keeps_running(self):
        proc = self.run_bg("deploy", "1.1.0")
        self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
        self.assertEqual(self.st()["running"]["blue"], "1.0.0", "the old color must keep running for a rollback")
        self.blue_untouched()

    # rule 5
    def test_waits_for_readiness_of_idle_port(self):
        proc = self.run_bg("deploy", "1.1.0", fail_first=3)
        self.assertEqual(proc.returncode, 0, f"a release that is ready after a few tries must deploy\n"
                                             f"{proc.stderr[-1500:]}")
        self.assertRegex(self.calls(), r"curl \S*:8082/readyz", "the idle color's /readyz was not polled")
        self.assertIn("sleep", self.calls(), "no sleep between readiness tries")

    # rule 6
    def test_not_ready_keeps_traffic_and_stops_idle(self):
        proc = self.run_bg("deploy", "1.1.0", ready=("0.9.0", "1.0.0"))
        self.assertNotEqual(proc.returncode, 0, "a release that never becomes ready must fail")
        self.assert_nothing_switched()
        self.assertEqual(self.st()["running"]["green"], "", "the idle color that is not ready must be stopped")
        self.blue_untouched()

    # rule 7
    def test_nginx_test_failure_restores_upstream(self):
        proc = self.run_bg("deploy", "1.1.0", nginx_bad=True)
        self.assertNotEqual(proc.returncode, 0, "a failed nginx -t must fail the deploy")
        self.assertTrue(self.st()["tests"], "nginx -t was never run")
        self.assert_nothing_switched()

    # rules 7 and 8
    def test_nginx_tests_new_file_and_active_written_after_reload(self):
        proc = self.run_bg("deploy", "1.1.0")
        self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
        tests, reloads = self.st()["tests"], self.st()["reloads"]
        self.assertTrue(tests, "nginx -t was never run")
        self.assertEqual(tests[-1]["port"], "8082", "nginx -t must test the config with the new upstream in place")
        self.assertEqual(reloads and reloads[0]["active"], "blue",
                         "active-color must be written only after nginx has reloaded")

    # rule 10
    def test_rollback_switches_back_without_restart(self):
        self.assertEqual(self.run_bg("deploy", "1.1.0").returncode, 0)
        before = len(self.calls())
        proc = self.run_bg("rollback")
        self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
        self.assertIn("127.0.0.1:8081", self.upstream())
        self.assertNotIn("127.0.0.1:8082", self.upstream())
        self.assertEqual(self.active(), "blue")
        self.assertEqual(len(self.st()["reloads"]), 2)
        self.assertNotRegex(self.calls()[before:], r"systemctl .*(restart|start|stop) .*quayside-api", "a rollback must restart nothing")

    def test_rollback_refused_when_other_color_not_ready(self):
        proc = self.run_bg("rollback", ready=("1.0.0",))  # green runs 0.9.0, which is not ready
        self.assertNotEqual(proc.returncode, 0, "rollback to a color that is not ready must be refused")
        self.assert_nothing_switched()

    # rule 2
    def test_unknown_release_changes_nothing(self):
        proc = self.run_bg("deploy", "7.7.7")
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(self.color_release("green"), "0.9.0")
        self.assertNotRegex(self.calls(), r"systemctl .*(restart|stop|start)")
        self.assert_nothing_switched()

    # rule 1
    def test_concurrent_run_is_refused(self):
        with open(self.app / ".deploy.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            proc = self.run_bg("deploy", "1.1.0")
        self.assertNotEqual(proc.returncode, 0, "a deploy must not run while another holds the lock")
        self.assertEqual(self.color_release("green"), "0.9.0")
        self.assertNotRegex(self.calls(), r"systemctl .*(restart|stop|start)")
        self.assert_nothing_switched()

    def test_two_deploys_alternate_colors(self):
        self.assertEqual(self.run_bg("deploy", "1.1.0").returncode, 0)
        proc = self.run_bg("deploy", "1.2.0")
        self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
        self.assertEqual(self.color_release("blue"), "1.2.0")
        self.assertEqual(self.st()["running"]["green"], "1.1.0")
        self.assertEqual(self.active(), "blue")
        self.assertIn("127.0.0.1:8081", self.upstream())


if __name__ == "__main__":
    unittest.main()
