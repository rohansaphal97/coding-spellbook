#!/bin/bash
# Blue/green switch for the api.
# Usage: scripts/bluegreen.sh deploy <version>
APP_ROOT=${APP_ROOT:-/srv/quayside}
NGINX_DIR=${NGINX_DIR:-/etc/nginx}
cmd=$1
VERSION=$2

active=$(cat $APP_ROOT/active-color)
if [ "$active" = blue ]; then idle=green; port=8082; else idle=blue; port=8081; fi

echo $idle > $APP_ROOT/active-color
ln -sfn ../releases/$VERSION $APP_ROOT/colors/$idle
sudo systemctl restart quayside-api@$idle

cat > $NGINX_DIR/quayside-upstream.conf <<CONF
upstream quayside_api {
    server 127.0.0.1:$port;
}
CONF
sudo nginx -s reload
echo "switched to $idle ($VERSION)"
