#!/bin/bash
# v16: dmh collector fix (collect.py restored in vps/bin) - run it now and verify
set -u
echo "--- date"; date -u
echo "--- repo head"; git -C /opt/meteo/repo log --oneline -3 2>&1; ls -la /opt/meteo/repo/vps/bin/collect.py 2>&1
echo "--- run dmh now"; systemctl reset-failed meteo-dmh.service 2>&1; systemctl start meteo-dmh.service 2>&1; sleep 3; systemctl status meteo-dmh.service --no-pager -l 2>&1 | tail -12
echo "--- status.json"; cat /var/www/meteo/status.json 2>&1 | head -40
echo "--- stations_live"; head -c 400 /var/www/meteo/stations_live.json 2>&1; echo
echo "--- now.json size"; ls -la --time-style=full-iso /var/www/meteo/now.json /var/meteo/data/dmh_observations.csv 2>&1
echo "--- other failed units"; systemctl list-units --state=failed --no-pager 2>&1 | head -20
echo "--- watchdog source"; sed -n '/^def watchdog/,$p' /opt/meteo/repo/vps/bin/collect_live.py | head -40
