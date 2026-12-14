#!/bin/bash
# fix 2: restore ownership of priv repo to root (as before), system-wide safe.directory, show deploy script, trigger deploy
echo "== owner before"; stat -c '%U:%G %n' /opt/meteo/priv /opt/meteo/priv/.git /opt/meteo/priv/vps
chown -R root:root /opt/meteo/priv
chown -R meteo:meteo /opt/meteo/priv/vps
git config --system --get-all safe.directory | grep -qx /opt/meteo/priv || git config --system --add safe.directory /opt/meteo/priv
echo "== system safe.directory"; git config --system --get-all safe.directory
echo "== owner after"; stat -c '%U:%G %n' /opt/meteo/priv /opt/meteo/priv/.git /opt/meteo/priv/vps
echo "== deploy script"; sed -n 1,60p /usr/local/bin/meteo-deploy.sh | sed -E 's/(token|TOKEN|ghp_|github_pat_)[A-Za-z0-9_=:-]*/<hidden>/g'
echo "== run deploy"; systemctl start meteo-deploy.service; sleep 12
journalctl -u meteo-deploy.service -n 12 --no-pager | tail -12
git -C /opt/meteo/priv log --oneline -4
