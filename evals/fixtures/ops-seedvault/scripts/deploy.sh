#!/bin/bash
# Switch the server to a release that is already unpacked in $APP_ROOT/releases/<version>.
# Usage: scripts/deploy.sh <version>
set -x

APP_ROOT=${APP_ROOT:-/srv/seedvault}
SERVICE_NAME=${SERVICE_NAME:-seedvault}
HEALTH_URL=${HEALTH_URL:-http://127.0.0.1:8080/healthz}
VERSION=$1

cd $APP_ROOT
ln -sfn releases/$VERSION current
sudo systemctl restart $SERVICE_NAME
echo "deployed $VERSION"

# Tell the volunteers' chat room.
curl -s -X POST -H "Authorization: Bearer $DEPLOY_TOKEN" -d "text=seedvault $VERSION deployed" $NOTIFY_URL
