#!/bin/bash
# ops: запуск загрузки истории (фоновые задачи, можно перезапускать: докачивают с места остановки)
cd /opt/meteo/repo
for j in smn openmeteo; do
  systemctl is-active --quiet meteo-bf-$j || systemd-run --unit=meteo-bf-$j --uid=meteo --working-directory=/opt/meteo/repo /usr/bin/python3 vps/bin/backfill.py $j
done
sleep 20
echo "== задачи"; systemctl list-units 'meteo-bf-*' --no-pager
echo "== объём"; du -sh /var/meteo/data/smn /var/meteo/data/reanalysis 2>&1
echo "== файлов smn"; ls /var/meteo/data/smn | wc -l
echo "== логи"; journalctl -u meteo-bf-smn -u meteo-bf-openmeteo -n 10 --no-pager 2>&1
