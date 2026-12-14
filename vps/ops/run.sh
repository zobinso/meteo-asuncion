#!/bin/bash
# v13: re-post last DMH warning to the channel
set -u
F=/var/meteo/data/tgfeed.json
echo "--- before"; cat $F; echo
python3 - <<'PY'
import json
f="/var/meteo/data/tgfeed.json"
d=json.load(open(f))
d["avisos"]={}
json.dump(d,open(f,"w"))
print("avisos dedupe cleared")
PY
systemctl start meteo-tg.service
sleep 8
echo "--- after"; cat $F; echo
journalctl -u meteo-tg.service -n 15 --no-pager 2>&1 | sed -E 's/bot[0-9]+:[A-Za-z0-9_-]+/bot<hidden>/g'
