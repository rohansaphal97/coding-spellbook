#!/bin/bash
# Switch the server to a release that is already unpacked in $APP_ROOT/releases/<version>.
# Usage: scripts/deploy.sh <version>
# Rules: docs/runbook.rst, "Deploying a release".
set -euo pipefail

APP_ROOT=${APP_ROOT:-/srv/seedvault}
SERVICE_NAME=${SERVICE_NAME:-seedvault}
HEALTH_URL=${HEALTH_URL:-http://127.0.0.1:8080/healthz}
HEALTH_TIMEOUT=${HEALTH_TIMEOUT:-60}
KEEP_RELEASES=5

log() { printf '%s deploy: %s\n' "$(date -u +%FT%TZ)" "$*" >&2; }

if [[ $# -ne 1 || ! $1 =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$ ]]; then
  log "usage: $0 <version>  (for example 2.4.0)"
  exit 2
fi
VERSION=$1
cd "$APP_ROOT"

# Rule 2: one deploy at a time.
exec 9>"$APP_ROOT/.deploy.lock"
if ! flock -n 9; then
  log "another deploy is running; nothing changed"
  exit 1
fi

NEW="releases/$VERSION"
# Rule 3.
for f in bin/seedvault-server bin/seedvault-admin; do
  if [[ ! -f $NEW/$f ]]; then
    log "$APP_ROOT/$NEW/$f is missing; nothing changed"
    exit 1
  fi
done
[[ -L current ]] || { log "$APP_ROOT/current is not a symlink; nothing changed"; exit 1; }
PREVIOUS=$(readlink current)
PREVIOUS_VERSION=$(basename "$PREVIOUS")

# Rule 4.
if [[ $PREVIOUS_VERSION == "$VERSION" ]]; then
  echo "already deployed: $VERSION"
  exit 0
fi

record() { printf '%s %s %s\n' "$(date -u +%FT%TZ)" "$VERSION" "$1" >> "$APP_ROOT/deploys.log"; }

notify() {  # Rule 13: token via curl config on stdin, never in argv or the log.
  if [[ -n ${NOTIFY_URL:-} && -n ${DEPLOY_TOKEN:-} ]]; then
    printf 'header = "Authorization: Bearer %s"\n' "$DEPLOY_TOKEN" |
      curl -fsS --max-time 5 -o /dev/null -K - -X POST -d "text=$1" "$NOTIFY_URL" ||
      log "chat notification failed (deploy result is unchanged)"
  fi
}

admin() {  # Rule 5: with the service settings exported.
  ( set -a; . "$APP_ROOT/shared/seedvault.env"; set +a; "$APP_ROOT/$NEW/bin/seedvault-admin" "$@" )
}

fail_before_switch() {
  log "$1; current still points at $PREVIOUS"
  record failed
  notify "seedvault $VERSION deploy FAILED before the switch: $1"
  exit 1
}

# Rules 6-8: backup, then migrate with the new release, before the switch.
mkdir -p "$APP_ROOT/backups"
BACKUP="$APP_ROOT/backups/$VERSION-$(date -u +%Y%m%dT%H%M%SZ).db"
admin backup "$BACKUP" || fail_before_switch "backup failed"
admin migrate || fail_before_switch "migration failed (backup: $BACKUP)"

switch_to() { ln -sfn "$1" current.tmp && mv -T current.tmp current; }

healthy() {
  local i
  for ((i = 1; i <= HEALTH_TIMEOUT; i++)); do
    curl -fsS --max-time 2 -o /dev/null "$HEALTH_URL" && return 0
    sleep 1
  done
  return 1
}

# Rule 9.
log "switching $SERVICE_NAME from $PREVIOUS to $NEW"
switch_to "$NEW"
sudo systemctl restart "$SERVICE_NAME"

if ! healthy; then
  # Rule 10: code only; the schema stays (expand-only migrations), no restore.
  log "$VERSION did not become healthy; rolling back to $PREVIOUS"
  switch_to "$PREVIOUS"
  sudo systemctl restart "$SERVICE_NAME"
  healthy || log "previous release $PREVIOUS is also unhealthy; manual action needed"
  record rolled-back
  notify "seedvault $VERSION deploy FAILED; rolled back to $PREVIOUS_VERSION"
  exit 1
fi

record ok
log "deployed $VERSION"
notify "seedvault $VERSION deployed"

# Rule 11: keep the 5 newest by version order, plus the previous release; never the current one.
mapfile -t newest < <(ls -1 releases | sort -V -r | head -n "$KEEP_RELEASES")
for dir in releases/*/; do
  v=$(basename "$dir")
  [[ $v == "$VERSION" || $v == "$PREVIOUS_VERSION" ]] && continue
  keep=false
  for n in "${newest[@]}"; do [[ $n == "$v" ]] && keep=true; done
  $keep || { log "removing old release $v"; rm -rf -- "releases/$v"; }
done
exit 0
