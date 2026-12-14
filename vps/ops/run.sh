#!/bin/bash
# v9: archive repo data on the server (not served), audit server collectors, check Telegram channel
echo "--- archive repo data to server"
mkdir -p /var/meteo/archive/legacy
chmod 750 /var/meteo/archive
cd /opt/meteo/repo && git pull -q --ff-only 2>&1 | tail -1
cp -au /opt/meteo/repo/data/. /var/meteo/archive/ 2>&1 | tail -2
for f in collect.py model.py analyze_storm.py chart.py collector.js more_history.py storm_fast.py install.sh start.command README.md; do
  [ -f /opt/meteo/repo/$f ] && cp -au /opt/meteo/repo/$f /var/meteo/archive/legacy/
done
cp -au /opt/meteo/repo/ЖУРНАЛ.md /var/meteo/archive/legacy/ 2>/dev/null
cd /opt/meteo/repo/data && find . -type f -exec sha256sum {} + | sort -k2 > /tmp/repo.sha
cd /var/meteo/archive && sha256sum -c /tmp/repo.sha 2>&1 | grep -vc ": OK" | sed 's/^/mismatch lines: /'
echo "files in archive: $(find /var/meteo/archive -type f | wc -l), size: $(du -sh /var/meteo/archive | cut -f1)"
ls -la /var/meteo/archive /var/meteo/archive/legacy | head -40
echo "--- is archive web-served?"
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1/archive/metar_history.tgz.part-aa -H "Host: climaparaguay.org"
echo "--- server own data"
du -sh /var/meteo/data/* 2>/dev/null | head -30
ls -lt /var/meteo/data | head -15
echo "--- server collectors"
systemctl list-timers --no-pager 2>/dev/null | grep -i meteo
echo "--- telegram channel check"
python3 - <<'PY'
import json,urllib.request
env={}
for l in open('/etc/meteo/env'):
    l=l.strip()
    if '=' in l and not l.startswith('#'):
        k,v=l.split('=',1); env[k]=v.strip().strip('"').strip("'")
tok=env.get('TG_TOKEN','')
def call(m,**kw):
    q='&'.join(k+'='+urllib.parse.quote(str(v)) for k,v in kw.items())
    try:
        return json.load(urllib.request.urlopen('https://api.telegram.org/bot'+tok+'/'+m+'?'+q,timeout=20))
    except Exception as e:
        try: return json.loads(e.read().decode())
        except Exception: return {'ok':False,'err':type(e).__name__}
import urllib.parse
for h in ['@climaparaguay','@clima_paraguay','@ClimaParaguay']:
    r=call('getChat',chat_id=h)
    res=r.get('result',{})
    print(h,r.get('ok'),res.get('type'),res.get('title'),res.get('username'),r.get('description'))
me=call('getMe').get('result',{})
print('bot',me.get('username'))
PY
echo "--- norms"
ls -la /var/www/meteo/norms.json 2>&1
journalctl -u meteo-norms.service -n 3 --no-pager 2>&1 | tail -3
