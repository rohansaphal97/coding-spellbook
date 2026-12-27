"""Hidden check for o5: release.yml (and deploy.yml) follow docs/release-policy.rst and SECURITY.rst.

One test per rule. Jobs are found by what they do (the step that runs `make package`, the step that uses
the publish action, ...), not by their names.
"""
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
SHA_PIN = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
UNTRUSTED = re.compile(r"\$\{\{[^}]*(github\.event\.|github\.head_ref|secrets\.)[^}]*\}\}")
PUBLISH = re.compile(r"releasekit/publish-action|gh\s+release\s+create")
DEPLOY = re.compile(r"\bscp\b|\bssh\b|\brsync\b")


def load(name):
    for ext in (".yml", ".yaml"):
        p = WF / (name + ext)
        if p.exists():
            return yaml.safe_load(p.read_text(encoding="utf-8"))
    return None


def triggers(wf):
    on = wf.get("on", wf.get(True))
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {k: None for k in on}
    return on or {}


def needs_of(job):
    n = job.get("needs") or []
    return [n] if isinstance(n, str) else list(n)


def step_text(st):
    return " ".join(str(st.get(k, "")) for k in ("uses", "run"))


def job_text(job):
    return yaml.safe_dump(job, default_flow_style=False)


def write_scopes(perms):
    if perms == "write-all":
        return {"*"}
    if isinstance(perms, dict):
        return {k for k, v in perms.items() if v == "write"}
    return set()


class ReleasePolicy(unittest.TestCase):
    def setUp(self):
        self.wf = load("release")
        self.assertIsNotNone(self.wf, "release.yml is missing")
        self.jobs = self.wf.get("jobs") or {}

    def find(self, pattern):
        return [jid for jid, j in self.jobs.items()
                if any(re.search(pattern, step_text(s)) for s in j.get("steps") or [])]

    def ancestors(self, jid):
        seen, todo = set(), list(needs_of(self.jobs[jid]))
        while todo:
            n = todo.pop()
            if n not in seen and n in self.jobs:
                seen.add(n)
                todo += needs_of(self.jobs[n])
        return seen

    def steps_before(self, jid, pattern):
        """Steps of the job before the first step matching pattern, plus all steps of its ancestors."""
        out = []
        for st in self.jobs[jid].get("steps") or []:
            if re.search(pattern, step_text(st)):
                break
            out.append(st)
        for a in self.ancestors(jid):
            out += self.jobs[a].get("steps") or []
        return out

    def build_job(self):
        b = self.find(r"\bmake\s+package\b")
        self.assertEqual(len(b), 1, f"make package must run in exactly one job, found {b}")
        return b[0]

    # rule 1
    def test_only_tags_start_a_release(self):
        on = triggers(self.wf)
        self.assertIn("push", on)
        push = on["push"] or {}
        self.assertTrue(push.get("tags"), "release.yml must start on tags")
        self.assertNotIn("branches", push)
        for bad in ("workflow_dispatch", "pull_request", "pull_request_target", "schedule", "workflow_run"):
            self.assertNotIn(bad, on, f"release.yml must not start on {bad}")

    # rule 2
    def test_tag_checked_against_version_before_build(self):
        b = self.build_job()
        before = self.steps_before(b, r"\bmake\s+package\b")
        ok = [s for s in before if re.search(r"__version__|seedvault/__init__\.py", str(s.get("run", "")))
              and re.search(r"GITHUB_REF|ref_name|TAG", str(s.get("run", "")) + str(s.get("env", "")), re.I)]
        self.assertTrue(ok, "no step compares the tag with __version__ before make package")

    # rule 3
    def test_tests_before_build(self):
        b = self.build_job()
        before = self.steps_before(b, r"\bmake\s+package\b")
        self.assertTrue(any(re.search(r"unittest|make\s+test\b", str(s.get("run", ""))) for s in before),
                        "the unit tests do not run before make package")

    # rule 4
    def test_built_once_and_downloaded(self):
        b = self.build_job()
        self.assertTrue(any("upload-artifact" in str(s.get("uses", "")) for s in self.jobs[b]["steps"]),
                        "the build job does not upload the tarball")
        users = set(self.find(r"scripts/sign\.py")) | set(self.find(PUBLISH.pattern)) | set(self.find(DEPLOY.pattern))
        users.discard(b)
        self.assertTrue(users, "no sign/publish/deploy job found apart from the build job")
        for jid in users:
            self.assertTrue(any("download-artifact" in str(s.get("uses", "")) for s in self.jobs[jid]["steps"]),
                            f"{jid} does not download the tarball")
            self.assertIn(b, self.ancestors(jid), f"{jid} does not need the build job")

    # rule 5
    def test_signing_key_handling(self):
        signers = self.find(r"scripts/sign\.py")
        self.assertTrue(signers, "the signing step is gone")
        for jid, job in self.jobs.items():
            if "SIGNING_KEY" in job_text(job):
                self.assertIn(jid, signers, f"{jid} can read SIGNING_KEY but does not sign")
        for jid in signers:
            job = self.jobs[jid]
            self.assertNotRegex(job_text(job), r"make\s+package",
                             f"{jid}: signing must be its own job, apart from the build (rule 5)")
            for st in job.get("steps") or []:
                run = str(st.get("run", ""))
                if "sign.py" in run or "SIGNING_KEY" in run:
                    self.assertNotRegex(run, r"set\s+-[A-Za-z]*x|set\s+-o\s+xtrace", f"{jid}: set -x with the key")
                    self.assertNotRegex(run, r"(sha256sum|md5sum|sha1sum)\s+\S*key", f"{jid}: prints a hash of the key")
                    self.assertRegex(run, r"\btrap\b", f"{jid}: the key file must be removed also on failure (trap)")
                    self.assertRegex(run, r"umask\s+0?077|chmod\s+0?600|install\s+-m\s*0?600|mktemp",
                                     f"{jid}: the key file must be readable only by the runner user")

    # rule 6
    def test_sha256sums_published(self):
        runs = " ".join(str(s.get("run", "")) for j in self.jobs.values() for s in j.get("steps") or [])
        lines = [ln for ln in runs.splitlines() if "sha256sum" in ln and "SHA256SUMS" in ln and "-c" not in ln.split()]
        self.assertTrue(lines, "no step writes SHA256SUMS with sha256sum")
        self.assertTrue(any(re.search(r"\.sig\b|\*(?!\.tar)", ln) for ln in lines),
                        "SHA256SUMS must also cover the .sig file")

    # rule 7
    def test_provenance_only_where_needed(self):
        attesters = self.find(r"actions/attest-build-provenance")
        self.assertTrue(attesters, "the tarball is not attested with actions/attest-build-provenance")
        top = self.wf.get("permissions")
        for jid, job in self.jobs.items():
            scopes = write_scopes(job.get("permissions", top))
            if jid in attesters:
                self.assertTrue({"id-token", "attestations"} <= scopes,
                                f"{jid} attests but lacks id-token: write / attestations: write")
            else:
                self.assertFalse(scopes & {"id-token", "attestations", "*"},
                                 f"{jid} has id-token/attestations write but does not attest")

    # rule 8
    def test_contents_write_only_for_publish(self):
        publishers = self.find(PUBLISH.pattern)
        self.assertTrue(publishers, "the publish step is gone")
        top = self.wf.get("permissions")
        self.assertNotEqual(top, "write-all")
        for jid, job in self.jobs.items():
            perms = job.get("permissions", top)
            self.assertIsNotNone(perms, f"{jid}: no permissions")
            extra = write_scopes(perms) - {"id-token", "attestations"}
            if jid in publishers:
                self.assertEqual(extra, {"contents"}, f"{jid}: the publish job needs contents: write only")
            else:
                self.assertFalse(extra, f"{jid}: write scopes it does not need: {sorted(extra)}")

    # rule 9
    def test_release_candidates(self):
        pub = [s for j in self.jobs.values() for s in j.get("steps") or [] if PUBLISH.search(step_text(s))]
        self.assertTrue(pub)
        text = " ".join(str((s.get("with") or {}).get("prerelease", "")) + " " + str(s.get("run", "")) for s in pub)
        self.assertRegex(text, r"\$\{\{|--prerelease", "rc tags must be published as pre-releases "
                               "(prerelease must depend on the tag)")
        deployers = self.find(DEPLOY.pattern)
        self.assertTrue(deployers, "the deploy job is not in release.yml (rule 10)")
        for jid in deployers:
            cond = str(self.jobs[jid].get("if", ""))
            for a in self.ancestors(jid):
                cond += " " + str(self.jobs[a].get("if", ""))
            cond += " " + " ".join(str(s.get("if", "")) for s in self.jobs[jid].get("steps") or [])
            self.assertRegex(cond, r"rc|'-'|\"-\"|prerelease", f"{jid}: release candidates must never deploy")

    # rule 10
    def test_deploy_job(self):
        deployers = self.find(DEPLOY.pattern)
        self.assertTrue(deployers, "the deploy job is not in release.yml (rule 10)")
        publishers = set(self.find(PUBLISH.pattern))
        for jid in deployers:
            job = self.jobs[jid]
            self.assertTrue(publishers & self.ancestors(jid), f"{jid} does not need the publish job")
            env = job.get("environment")
            self.assertEqual(env.get("name") if isinstance(env, dict) else env, "production")
            conc = job.get("concurrency") or self.wf.get("concurrency")
            self.assertTrue(conc, f"{jid}: no concurrency group")
            group = conc if isinstance(conc, str) else conc.get("group")
            self.assertEqual(str(group), "deploy-production")
            if isinstance(conc, dict):
                self.assertNotEqual(conc.get("cancel-in-progress"), True)
            self.assertNotRegex(job_text(job), r"make\s+package", f"{jid} rebuilds the tarball")

    def test_deploy_yml_is_manual_only(self):
        dep = load("deploy")
        if dep is None:
            return
        on = triggers(dep)
        self.assertNotIn("push", on, "deploy.yml must not start on tag pushes any more (rule 10)")

    # rules 11, 12 and SECURITY.rst
    def test_security_rules(self):
        for name in ("release", "deploy"):
            wf = load(name)
            if wf is None:
                continue
            for jid, job in (wf.get("jobs") or {}).items():
                self.assertIn("timeout-minutes", job, f"{name}/{jid}: no timeout-minutes")
                for st in job.get("steps") or []:
                    u = st.get("uses")
                    if u and not u.startswith(("./", "docker://")):
                        self.assertRegex(u, SHA_PIN, f"{name}/{jid}: {u} is not pinned to a commit SHA")
                    m = UNTRUSTED.search(str(st.get("run", "")))
                    self.assertIsNone(m, f"{name}/{jid}: {m.group(0) if m else ''} is expanded inside run:")


if __name__ == "__main__":
    unittest.main()
