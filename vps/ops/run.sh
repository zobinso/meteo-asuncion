#!/bin/bash
# v12: inspect deploy wiring, create deploy key for private server repo, Telegram channel rights and state
echo "--- bot can publish to channel? (no visible post)"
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
me=call('getMe')['result']
m=call('getChatMember',chat_id='@climaparaguay',user_id=me['id']).get('result',{})
print('bot status:',m.get('status'),'can_post:',m.get('can_post_messages'))
PY
echo "--- tgfeed state"
cat /var/meteo/data/tgfeed.json; echo
grep -n "TG_CHANNEL\|TG_CHAT\|def send\|chat_id" /opt/meteo/repo/vps/bin/tg_feed.py | head -20
echo "--- deploy wiring"
cat /usr/local/bin/meteo-ops.sh 2>/dev/null | head -30
systemctl cat meteo-deploy.service 2>/dev/null | grep -v '^#' | head -20
ls /usr/local/bin | head -20
git -C /opt/meteo/repo remote -v | head -2
grep -l "/opt/meteo/repo" /etc/systemd/system/*.service /usr/local/bin/* 2>/dev/null | head -40
echo "--- deploy key"
mkdir -p /root/.ssh && chmod 700 /root/.ssh
[ -f /root/.ssh/meteo_priv ] || ssh-keygen -q -t ed25519 -N "" -f /root/.ssh/meteo_priv -C meteo-server
cat /root/.ssh/meteo_priv.pub
