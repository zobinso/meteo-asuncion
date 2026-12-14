#!/bin/bash
# v10: point Telegram feed at the public channel, verify bot rights
if ! grep -q '^TG_CHANNEL=' /etc/meteo/env; then echo 'TG_CHANNEL=@climaparaguay' >> /etc/meteo/env; fi
grep -c '^TG_CHANNEL=' /etc/meteo/env | sed 's/^/TG_CHANNEL lines: /'
python3 - <<'PY'
import json,urllib.request,urllib.parse
env={}
for l in open('/etc/meteo/env'):
    l=l.strip()
    if '=' in l and not l.startswith('#'):
        k,v=l.split('=',1); env[k]=v.strip().strip('"').strip("'")
tok=env['TG_TOKEN']
def call(m,**kw):
    q='&'.join(k+'='+urllib.parse.quote(str(v)) for k,v in kw.items())
    try:
        return json.load(urllib.request.urlopen('https://api.telegram.org/bot'+tok+'/'+m+'?'+q,timeout=20))
    except Exception as e:
        try: return json.loads(e.read().decode())
        except Exception: return {'ok':False}
me=call('getMe')['result']
m=call('getChatMember',chat_id='@climaparaguay',user_id=me['id'])
r=m.get('result',{})
print('bot status:',r.get('status'),'can_post:',r.get('can_post_messages'),'ok:',m.get('ok'),m.get('description'))
PY
rm -f /tmp/repo.sha
echo "--- archive intact"
du -sh /var/meteo/archive
ls /var/meteo/archive
