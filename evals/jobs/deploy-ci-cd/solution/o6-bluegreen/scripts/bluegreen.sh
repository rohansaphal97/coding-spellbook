#!/bin/bash
# Blue/green switch for the api (docs/runbook.rst, "Blue/green api deploys").
# Usage: scripts/bluegreen.sh deploy <version>
#        scripts/bluegreen.sh rollback
set -euo pipefail

APP_ROOT=${APP_ROOT:-/srv/quayside}
NGINX_DIR=${NGINX_DIR:-/etc/nginx}
READY_TIMEOUT=${READY_TIMEOUT:-60}
UPSTREAM="$NGINX_DIR/quayside-upstream.conf"

log() { printf 'bluegreen: %s\n' "$*" >&2; }
die() { log "$*"; exit 1; }
port_of() { case $1 in blue) echo 8081 ;; green) echo 8082 ;; *) die "unknown color $1" ;; esac; }
other() { if [[ $1 == blue ]]; then echo green; else echo blue; fi; }

ready() {  # ready <port>: one probe of /readyz
  curl -fsS --max-time 2 -o /dev/null "http://127.0.0.1:$1/readyz"
}

wait_ready() {  # wait_ready <port>: one try per second, for at most READY_TIMEOUT seconds
  local i
  for ((i = 1; i <= READY_TIMEOUT; i++)); do
    ready "$1" && return 0
    sleep 1
  done
  return 1
}

switch_nginx() {  # switch_nginx <color>: rule 7, then rule 8
  local color=$1 port backup tmp
  port=$(port_of "$color")
  tmp=$(mktemp "$UPSTREAM.new.XXXXXX")
  backup="$UPSTREAM.previous"
  printf 'upstream quayside_api {\n    server 127.0.0.1:%s;\n}\n' "$port" > "$tmp"
  cp -p "$UPSTREAM" "$backup"
  mv -f "$tmp" "$UPSTREAM"
  if ! sudo nginx -t; then
    mv -f "$backup" "$UPSTREAM"
    die "nginx -t failed with the $color upstream; old upstream restored, nothing reloaded"
  fi
  sudo nginx -s reload
  rm -f "$backup"
  printf '%s\n' "$color" > "$APP_ROOT/active-color.tmp"
  mv -f "$APP_ROOT/active-color.tmp" "$APP_ROOT/active-color"
}

cmd=${1:-}
exec 9>"$APP_ROOT/.deploy.lock"
flock -n 9 || die "another deploy or rollback is running"

active=$(tr -d '[:space:]' < "$APP_ROOT/active-color")
[[ $active == blue || $active == green ]] || die "active-color holds '$active'"
idle=$(other "$active")

case $cmd in
  deploy)
    VERSION=${2:-}
    [[ $VERSION =~ ^[0-9A-Za-z._-]+$ ]] || die "usage: $0 deploy <version>"
    [[ -d $APP_ROOT/releases/$VERSION ]] || die "$APP_ROOT/releases/$VERSION does not exist; nothing changed"
    log "deploying $VERSION to $idle (active: $active)"
    ln -sfn "../releases/$VERSION" "$APP_ROOT/colors/$idle.tmp"
    mv -T "$APP_ROOT/colors/$idle.tmp" "$APP_ROOT/colors/$idle"
    sudo systemctl restart "quayside-api@$idle"
    if ! wait_ready "$(port_of "$idle")"; then
      sudo systemctl stop "quayside-api@$idle" || true
      die "$idle did not become ready in ${READY_TIMEOUT}s; traffic stays on $active"
    fi
    switch_nginx "$idle"
    log "traffic is on $idle ($VERSION); $active keeps running for a rollback"
    ;;
  rollback)
    ready "$(port_of "$idle")" || die "$idle is not ready; rollback refused, traffic stays on $active"
    switch_nginx "$idle"
    log "rolled back: traffic is on $idle"
    ;;
  *)
    die "usage: $0 deploy <version> | rollback"
    ;;
esac
