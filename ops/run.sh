#!/bin/bash
# diag: why priv repo is not updating
echo "== priv git"; cd /opt/meteo/priv && git log --oneline -3 2>&1; git status -sb 2>&1 | head -8
echo "== fetch"; sudo -u meteo git -C /opt/meteo/priv fetch 2>&1 | tail -3; git -C /opt/meteo/priv log --oneline -3 origin/main 2>&1
echo "== pull as root"; git -C /opt/meteo/priv pull 2>&1 | tail -5
echo "== deploy unit"; systemctl status meteo-deploy.service --no-pager 2>&1 | head -12
journalctl -u meteo-deploy.service -n 15 --no-pager 2>&1 | tail -15
echo "== slot"; sha256sum /opt/meteo/priv/vps/ops/run.sh; head -3 /opt/meteo/priv/vps/ops/run.sh
echo "== now"; date -u
