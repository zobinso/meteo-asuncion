#!/bin/bash
# v15: diagnose "meteo collector silent / DMH" watchdog messages
set -u
echo "--- date"; date -u
echo "--- timers"; systemctl list-timers --all --no-pager 2>&1 | grep -i meteo | head -30
echo "--- dmh service"; systemctl status meteo-dmh.service --no-pager -l 2>&1 | tail -15
echo "--- dmh journal"; journalctl -u meteo-dmh.service -n 25 --no-pager 2>&1 | tail -25
echo "--- watchdog journal"; journalctl -u meteo-watchdog.service -n 25 --no-pager 2>&1 | tail -25
echo "--- watchdog script"; f=$(grep -h '^ExecStart' /etc/systemd/system/meteo-watchdog.service | sed 's/ExecStart=//;s/^[^ ]* //'); echo "$f"; for x in $f; do [ -f "$x" ] && { echo "## $x"; head -80 "$x"; }; done
echo "--- dmh unit"; cat /etc/systemd/system/meteo-dmh.service
echo "--- dmh files"; ls -la --time-style=full-iso /var/meteo/data/dmh_live 2>&1 | tail -8; ls -la --time-style=full-iso /var/meteo/data | head -30
echo "--- source reach"; for u in https://www.meteorologia.gov.py https://www.meteorologia.gov.py/observaciones; do echo -n "$u "; curl -s -o /dev/null -m 20 -w "%{http_code} %{time_total}s\n" "$u"; done
