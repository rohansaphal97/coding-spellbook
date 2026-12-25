#!/usr/bin/env bash
# All repo checks. CI runs this on every push and pull request; run it before each commit.
#   1. plugin manifests are valid JSON
#   2. privacy scan (files, history, commit emails)
#   3. secret scan with gitleaks (files and history), if gitleaks is installed
#   4. manifest shape and script reviews
#   (phase 3 adds: scripts/build.py --check)
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
problems=0
fail() { echo "FAIL  $*"; problems=$((problems + 1)); }

echo "== 1. plugin manifests"
for f in .claude-plugin/plugin.json .claude-plugin/marketplace.json; do
  python3 -m json.tool "$f" >/dev/null 2>&1 && echo "ok    $f" || fail "$f is not valid JSON"
done

echo "== 2. privacy scan"
python3 scripts/privacy_scan.py || fail "privacy scan found personal data"

echo "== 3. secret scan"
GITLEAKS="${GITLEAKS:-$(command -v gitleaks || true)}"
if [[ -n "$GITLEAKS" ]]; then
  "$GITLEAKS" git --redact --no-banner . && echo "ok    no secrets in history" || fail "gitleaks found a secret"
  "$GITLEAKS" dir --redact --no-banner . && echo "ok    no secrets in files" || fail "gitleaks found a secret"
else
  fail "gitleaks is not installed (set GITLEAKS=/path/to/gitleaks)"
fi

echo "== 4. manifest"
python3 scripts/check_manifest.py || fail "manifest problems"

[[ $problems -eq 0 ]] && echo "check.sh: all checks passed" || echo "check.sh: $problems problem(s)"
exit $(( problems > 0 ))
