#!/bin/bash
# v11: can the bot publish to the channel? (sendChatAction posts nothing visible)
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
r=call('sendChatAction',chat_id='@climaparaguay',action='typing')
print('channel action:',r.get('ok'),r.get('description'))
a=call('getChatAdministrators',chat_id='@climaparaguay')
print('admins call:',a.get('ok'),a.get('description'))
PY
