#!/bin/bash
# Подключение домена climaparaguay.org и страницы /estado.html
set -u
ln -sf /opt/meteo/repo/site/estado.html /var/www/meteo/estado.html
cp -n /etc/caddy/Caddyfile /etc/caddy/Caddyfile.pre-org
sed -i 's/climaparaguay\.com\.py/climaparaguay.org/g' /etc/caddy/Caddyfile
grep -n 'climaparaguay' /etc/caddy/Caddyfile
if caddy validate --config /etc/caddy/Caddyfile 2>&1 | tail -2; then systemctl reload caddy && echo "caddy reload ok"; fi
echo "== DNS"
getent hosts climaparaguay.org www.climaparaguay.org
sleep 25
echo "== HTTPS"
curl -sI --max-time 20 https://climaparaguay.org | head -4
curl -sI --max-time 20 http://85.208.157.180/estado.html | head -1
echo "== caddy log"
journalctl -u caddy -n 8 --no-pager | cut -c1-220
