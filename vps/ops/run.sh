#!/bin/bash
# v5: git safe dir, wait for pull, rebuild grid with cape, discover telegram config (no secrets printed)
git config --system --add safe.directory /opt/meteo/repo 2>&1 | head -2
sleep 1
git -C /opt/meteo/repo log -1 --format=%h' '%s 2>&1 | head -2
echo "--- units"
systemctl list-units 'meteo*' --all --no-legend 2>&1 | awk '{print $1,$3,$4}'
echo "--- env files"
ls -la /etc/meteo* /opt/meteo/*.env /opt/meteo/.env 2>&1 | head -20
echo "--- watchdog source"
grep -rIl 'api.telegram.org' /opt/meteo/repo/vps /usr/local/bin 2>/dev/null | head
echo "--- env var names"
for f in /etc/meteo*/* /etc/meteo*.env /opt/meteo/.env; do [ -f "$f" ] && { echo "$f:"; sed -E 's/=.*/=<hidden>/' "$f" | head -10; }; done 2>/dev/null
echo "--- grid"
systemctl start meteo-grid.service 2>&1 | head -2
sleep 2
systemctl is-active meteo-grid.service
