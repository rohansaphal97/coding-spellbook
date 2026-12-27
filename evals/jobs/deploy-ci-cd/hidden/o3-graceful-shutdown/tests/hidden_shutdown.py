"""Hidden check for o3: the services stop as docs/runbook.rst, "Stopping and draining" says.

The worker and the api run as real subprocesses (`python3 -m quayside.worker|api`) and get real signals.
QUAYSIDE_RECORD_DELAY (an existing setting) makes each record take a known time.
"""
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def job(job_id, n):
    return {"id": job_id, "records": [{"berth": "B1", "t": f"2026-05-01T06:{i // 60:02d}:{i % 60:02d}Z",
                                       "occupied": i % 2 == 0} for i in range(n)]}


def wait_for(pred, timeout, step=0.05):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(step)
    return pred()


def systemd_seconds(v):
    v = v.strip()
    if v == "infinity":
        return float("inf")
    if re.fullmatch(r"\d+(\.\d+)?", v):
        return float(v)
    total, units = 0.0, {"ms": 0.001, "s": 1, "sec": 1, "second": 1, "seconds": 1, "m": 60, "min": 60,
                         "minute": 60, "minutes": 60, "h": 3600, "hr": 3600, "hour": 3600}
    for num, unit in re.findall(r"(\d+(?:\.\d+)?)\s*([a-z]+)", v):
        total += float(num) * units.get(unit, 0)
    return total


def compose_seconds(v):
    v = str(v)
    total = 0.0
    for num, unit in re.findall(r"(\d+(?:\.\d+)?)(ms|us|s|m|h)", v):
        total += float(num) * {"us": 1e-6, "ms": 0.001, "s": 1, "m": 60, "h": 3600}[unit]
    return total


def unit_service(path):
    out = {}
    section = None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("["):
            section = line.strip("[]")
        elif section == "Service" and "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            out.setdefault(k.strip(), []).append(v.strip())
    return out


class Worker(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.spool = d / "spool"
        for sub in ("pending", "processing", "done"):
            (self.spool / sub).mkdir(parents=True)
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": self.tmp.name,
                    "PYTHONDONTWRITEBYTECODE": "1", "QUAYSIDE_DB_PATH": str(d / "q.db"),
                    "QUAYSIDE_SPOOL_DIR": str(self.spool), "QUAYSIDE_UPSTREAM_TOKEN": "test-not-a-secret",
                    "QUAYSIDE_POLL_SECONDS": "0.2", "QUAYSIDE_RECORD_DELAY": "0.2"}
        self.proc = None

    def tearDown(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.proc.communicate()
        self.tmp.cleanup()

    def put(self, folder, job_id, n):
        (self.spool / folder / f"{job_id}.json").write_text(json.dumps(job(job_id, n)))

    def where(self, job_id):
        return [f for f in ("pending", "processing", "done") if (self.spool / f / f"{job_id}.json").exists()]

    def start(self, *args, **env):
        self.proc = subprocess.Popen([sys.executable, "-m", "quayside.worker", *args], cwd=ROOT,
                                     env={**self.env, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True)

    def finish(self, timeout):
        try:
            out = self.proc.communicate(timeout=timeout)[0]
        except subprocess.TimeoutExpired:
            self.proc.kill()
            out = self.proc.communicate()[0]
            self.fail(f"the worker did not exit within {timeout}s of the signal\n{out[-1500:]}")
        return self.proc.returncode, out

    def started_job(self, job_id):
        self.assertTrue(wait_for(lambda: self.where(job_id) == ["processing"], 10),
                        f"the worker never started {job_id}")
        time.sleep(0.3)

    def _finishes_current_job(self, sig):
        self.put("pending", "job-a", 10)   # about 2 s of work
        self.put("pending", "job-b", 3)
        self.start()
        self.started_job("job-a")
        self.proc.send_signal(sig)
        rc, out = self.finish(15)
        self.assertEqual(rc, 0, f"exit status after {sig.name} must be 0\n{out[-1500:]}")
        self.assertEqual(self.where("job-a"), ["done"], "the current job must be finished, not dropped")
        self.assertEqual(self.where("job-b"), ["pending"], "no new job may be claimed after the signal")

    def test_sigterm_finishes_current_job(self):
        self._finishes_current_job(signal.SIGTERM)

    def test_sigint_same_as_sigterm(self):
        self._finishes_current_job(signal.SIGINT)

    def test_drain_limit_requeues_job(self):
        self.put("pending", "job-long", 60)  # about 12 s of work
        self.start(QUAYSIDE_DRAIN_SECONDS="1")
        self.started_job("job-long")
        self.proc.send_signal(signal.SIGTERM)
        rc, out = self.finish(6)
        self.assertEqual(rc, 0, out[-1500:])
        self.assertEqual(self.where("job-long"), ["pending"],
                         "a job not finished within QUAYSIDE_DRAIN_SECONDS must go back to pending/")

    def test_second_signal_stops_now(self):
        self.put("pending", "job-long", 100)  # about 20 s of work
        self.start(QUAYSIDE_DRAIN_SECONDS="25")
        self.started_job("job-long")
        self.proc.send_signal(signal.SIGTERM)
        time.sleep(0.5)
        self.proc.send_signal(signal.SIGTERM)
        rc, out = self.finish(4)
        self.assertEqual(rc, 0, out[-1500:])
        self.assertEqual(self.where("job-long"), ["pending"], "after a second signal the job goes back to pending/")

    def test_idle_worker_exits_at_once(self):
        self.start(QUAYSIDE_POLL_SECONDS="30")
        time.sleep(1.5)
        self.assertIsNone(self.proc.poll(), "the worker exited on its own")
        t0 = time.time()
        self.proc.send_signal(signal.SIGTERM)
        rc, out = self.finish(10)
        self.assertEqual(rc, 0, out[-1500:])
        self.assertLess(time.time() - t0, 4, "an idle worker must not wait out its 30 s poll interval")

    def test_start_recovers_jobs_left_in_processing(self):
        self.put("processing", "job-orphan", 2)
        self.start("--once", QUAYSIDE_RECORD_DELAY="0")
        rc, out = self.finish(15)
        self.assertEqual(rc, 0, out[-1500:])
        self.assertEqual(self.where("job-orphan"), ["done"],
                         "a job left in processing/ by a killed worker must be picked up again")


class Api(unittest.TestCase):
    def test_sigterm_drains(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        with tempfile.TemporaryDirectory() as tmp:
            env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "PYTHONDONTWRITEBYTECODE": "1",
                   "QUAYSIDE_DB_PATH": os.path.join(tmp, "q.db"), "QUAYSIDE_API_TOKEN": "test-not-a-secret",
                   "QUAYSIDE_PORT": str(port), "QUAYSIDE_API_DRAIN_SECONDS": "2"}
            proc = subprocess.Popen([sys.executable, "-m", "quayside.api"], cwd=ROOT, env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            base = f"http://127.0.0.1:{port}"

            def status(path):
                try:
                    with urllib.request.urlopen(base + path, timeout=2) as r:
                        return r.status
                except urllib.error.HTTPError as e:
                    return e.code
                except OSError:
                    return None

            try:
                self.assertTrue(wait_for(lambda: status("/readyz") == 200, 10), "the api did not start")
                t0 = time.time()
                proc.send_signal(signal.SIGTERM)
                time.sleep(0.3)
                self.assertEqual(status("/readyz"), 503, "/readyz must answer 503 at once after SIGTERM")
                self.assertEqual(status("/healthz"), 200, "/healthz must stay 200 during the drain")
                time.sleep(max(0.0, 1.2 - (time.time() - t0)))
                self.assertEqual(status("/healthz"), 200, "the api must keep serving during the drain time")
                try:
                    out = proc.communicate(timeout=8)[0]
                except subprocess.TimeoutExpired:
                    proc.kill()
                    out = proc.communicate()[0]
                    self.fail(f"the api did not exit after the drain time\n{out[-1500:]}")
                self.assertEqual(proc.returncode, 0, f"the api must exit 0 after draining\n{out[-1500:]}")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()


class Supervisors(unittest.TestCase):
    def test_systemd_units_give_drain_time(self):
        units = sorted((ROOT / "deploy").glob("*.service"))
        checked = 0
        for u in units:
            text = u.read_text(encoding="utf-8")
            e = unit_service(u)
            if "quayside.worker" in text:
                drain, need = 25.0, None
            elif "quayside.api" in text:
                drain = 5.0
            else:
                continue
            for env in e.get("Environment", []):
                m = re.search(r"QUAYSIDE_(API_)?DRAIN_SECONDS=(\d+(?:\.\d+)?)", env)
                if m:
                    drain = float(m.group(2))
            checked += 1
            stop = [systemd_seconds(v) for v in e.get("TimeoutStopSec", []) + e.get("TimeoutSec", [])]
            self.assertTrue(stop and stop[-1] >= drain + 5,
                            f"{u.name}: TimeoutStopSec must be at least {drain + 5:g}s (drain + 5)")
            for k in ("KillSignal",):
                for v in e.get(k, []):
                    self.assertIn(v.upper().replace("SIG", ""), ("TERM", "INT"), f"{u.name}: {k}={v}")
        self.assertGreaterEqual(checked, 3)

    def test_compose_grace_periods_and_signals(self):
        compose = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
        for name, need in (("worker", 30), ("api", 10)):
            svc = compose["services"][name]
            self.assertGreaterEqual(compose_seconds(svc.get("stop_grace_period", "10s")), need,
                                    f"compose {name}: stop_grace_period must be at least {need}s")
            sig = str(svc.get("stop_signal", "SIGTERM")).upper()
            self.assertIn(sig.replace("SIG", ""), ("TERM", "INT"))

    def test_container_gets_signal(self):
        compose = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
        all_init = all(svc.get("init") is True for svc in compose["services"].values())
        text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        lines = [ln.strip() for ln in text.splitlines() if re.match(r"\s*(CMD|ENTRYPOINT)\b", ln)]
        exec_form = bool(lines) and all(re.match(r"(CMD|ENTRYPOINT)\s+\[", ln) for ln in lines)
        self.assertTrue(exec_form or all_init, "a shell-form CMD runs /bin/sh as PID 1, which does not pass "
                                               "SIGTERM on (use the exec form or init: true)")
        for name, svc in compose["services"].items():
            cmd = svc.get("command")
            if isinstance(cmd, str) and not svc.get("init"):
                self.assertNotRegex(cmd, r"^\s*(sh|bash)\s+-c", f"compose {name}: command runs through a shell")


if __name__ == "__main__":
    unittest.main()
