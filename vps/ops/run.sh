#!/bin/bash
# ops: проверка состояния сервера (запускается исполнителем, вывод идёт в /ops.txt)
date -u
echo "== status"; cat /var/www/meteo/status.json; echo
echo "== stations"; head -c 300 /var/www/meteo/stations_live.json; echo
echo "== radar"; ls /var/meteo/data/radar 2>&1 | head; tail -3 /var/meteo/data/radar/manifest.csv 2>&1
echo "== timers"; systemctl list-timers 'meteo-*' --no-pager
echo "== failed"; systemctl --failed --no-pager
for u in dmh aviation smn radar glm abi deploy; do echo "-- $u"; journalctl -u meteo-$u -n 6 --no-pager 2>&1; done
echo "== disk"; df -h /; du -sh /var/meteo/data/* 2>/dev/null
