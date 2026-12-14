#!/bin/bash
# v17: prepare private-repo switch (read-only checks + readiness)
set -u
echo "--- date"; date -u
echo "--- refs to public repo path"; grep -rn "/opt/meteo/repo" /etc/systemd/system /etc/caddy /usr/local/bin /etc/cron.d /opt/meteo/priv 2>/dev/null | grep -v "^/opt/meteo/priv/.git" | cut -c1-170 | head -60
echo "--- priv checkout"; ls -la /opt/meteo/priv 2>&1 | head; git -C /opt/meteo/priv log --oneline -2 2>&1
echo "--- meteo-ops.sh"; cat /usr/local/bin/meteo-ops.sh
echo "--- deploy unit"; systemctl cat meteo-deploy.service meteo-deploy.timer 2>&1 | head -30
echo "--- user"; id meteo; ls -la /root/.ssh 2>&1 | head
echo "--- caddy root"; grep -n "root\|file_server\|handle\|reverse_proxy" /etc/caddy/Caddyfile 2>&1 | head -20
echo "--- site source"; ls -la /var/www/meteo | head -20; grep -rn "site/" /etc/systemd/system/meteo-*.service /usr/local/bin/*meteo* 2>/dev/null | head
