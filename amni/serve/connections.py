import json,os,re,secrets,signal,subprocess,sys,threading,time
from pathlib import Path
import requests
from fastapi import APIRouter,FastAPI,HTTPException,Request
from fastapi.responses import HTMLResponse
HOME=Path(os.environ.get('AMNI_CONN_HOME') or Path.home()/'.config'/'amni'/'connections')
ROOT=Path(__file__).parents[2]
DEFAULT_MODEL=os.environ.get('AMNI_GGUF_URL','http://127.0.0.1:8797')
class ConnError(Exception):pass
def plain(e,what='the service')->str:
    if isinstance(e,ConnError):return str(e)
    t=f'{type(e).__name__} {e}'.lower();c=getattr(getattr(e,'response',None),'status_code',0)
    if c in (401,403) or 'sign-in failed (401' in t or 'sign-in failed (403' in t or 'unauthorized' in t:return f'{what} rejected the sign-in. Double-check the token or password and try again.'
    if c==429:return f'{what} says we are asking too often. Wait a minute and try again.'
    if c==409:return f'{what} says another program is already using this bot (a webhook or another running bot). Stop that one first, or make a new bot token.'
    if c==404:return f'{what} could not find that address. Check the link you pasted.'
    if c>=500:return f'{what} is having trouble right now (error {c}). Try again in a bit.'
    if any(x in t for x in ('connection','refused','resolve','unreachable','name or service','max retries')):return f"Couldn't reach {what}. Check the address and that the server is online."
    if 'timeout' in t or 'timed out' in t or 'did not answer' in t:return f'{what} took too long to answer. Check the address and try again.'
    return f'Something went wrong with {what}: {type(e).__name__}: {str(e)[:140]}'
def redact(s,sec)->str:
    for v in (sec or {}).values():
        if v and len(str(v))>=4:s=str(s).replace(str(v),'•••')
    return str(s)
def call(method,url,what,headers=None,**kw):
    try:
        r=requests.request(method,url,headers=headers,timeout=17,**kw)
        if r.status_code>=400:raise ConnError(plain(type('E',(Exception,),{'response':r})(),what))
        return r.json() if r.content else {}
    except requests.RequestException as e:raise ConnError(plain(e,what))
def chunk(t:str,n:int)->list:
    t=str(t or '').strip();o=[]
    while len(t)>n:
        i=t.rfind('\n',0,n);i=i if i>n//2 else n;o.append(t[:i].strip());t=t[i:].strip()
    return o+[t] if t else o
def fld(key,label,secret=False,help='',ph='',req=True,typ=None):return {'key':key,'label':label,'secret':secret,'help':help,'placeholder':ph,'required':req,'type':typ or ('password' if secret else 'text')}
class Adapter:
    kind='';label='';status='ready';blurb='';fields=[];links=[];steps=[];hermes=True
    def spec(s):return {'kind':s.kind,'label':s.label,'status':s.status,'blurb':s.blurb,'fields':s.fields,'links':s.links,'steps':s.steps}
    def test(s,f,sec):raise ConnError(f'{s.label} is on the roadmap and not available yet.')
    def run(s,f,sec,on_msg,stop,log):raise ConnError(f'{s.label} is on the roadmap and not available yet.')
    def send(s,f,sec,chan,text,reply_to=None):raise ConnError(f'{s.label} is on the roadmap and not available yet.')
class HavenAdapter(Adapter):
    kind='haven';label='Haven';blurb='Your Haven chat server. Full Ami features: tools, memory, Havoc games, fairness checks, images.'
    fields=[fld('url','Server address',ph='https://haven.example.com',help='The link you open Haven with.',typ='url'),fld('username','Username',req=False,help='Use a username and password, or paste a token below.'),fld('password','Password',True,req=False),fld('token','Token (instead of a password)',True,req=False,help='Optional. A Haven login token also works.')]
    links=[{'label':'Haven server help','url':'https://github.com/Amni-Scient'}];steps=['Paste your Haven server address.','Enter the bot account username and password (or a token).','Press Test connection, then tick the channels the bot may talk in.']
    def env(s,f,sec):return {'AMI_HAVEN_URL':f.get('url',''),'AMI_HAVEN_USER':f.get('username',''),'AMI_HAVEN_PASSWORD':sec.get('password',''),'AMI_HAVEN_TOKEN':sec.get('token','')}
    def test(s,f,sec):
        if not f.get('url'):raise ConnError('Enter your Haven server address first.')
        if not (sec.get('token') or (f.get('username') and sec.get('password'))):raise ConnError('Enter a username and password, or paste a token.')
        from amni.serve import haven_ami as ha
        h=ha.Haven(s.env(f,sec))
        try:
            h.connect();ch=[c for c in h.list_channels() if not c['dm']];me=(h.me or {}).get('username') or f.get('username') or 'the bot'
            return f'Connected to {h.url} as {me}. Found {len(ch)} channels.',[{'id':c['code'],'name':'#'+str(c['name'])} for c in ch],{}
        except Exception as e:raise ConnError(plain(e,'Haven'))
        finally:
            try:h.sio and h.sio.disconnect()
            except Exception:pass
class DiscordAdapter(Adapter):
    kind='discord';label='Discord';blurb='A Discord bot in your server or DMs. Bot-token based, no code.'
    fields=[fld('token','Bot token',True,help='Paste the token from the Developer Portal → Bot → Reset Token.')]
    links=[{'label':'Create a bot (Developer Portal)','url':'https://discord.com/developers/applications'},{'label':'Token help','url':'https://discord.com/developers/docs/topics/oauth2#bots'}]
    steps=['Open the Developer Portal and press New Application.','Bot tab → Reset Token → copy it here.','On the same Bot tab turn ON Message Content Intent.','Press Test, then use the invite link to add the bot to your server.']
    api=lambda s:os.environ.get('AMNI_DISCORD_API','https://discord.com/api/v10')
    def hd(s,sec):return {'Authorization':'Bot '+sec.get('token','')}
    def test(s,f,sec):
        if not sec.get('token'):raise ConnError('Paste your Discord bot token first.')
        a=s.api();h=s.hd(sec);me=call('GET',a+'/users/@me','Discord',h);gs=call('GET',a+'/users/@me/guilds','Discord',h);ch=[]
        for g in gs:
            for c in call('GET',f"{a}/guilds/{g['id']}/channels",'Discord',h):
                if c.get('type') in (0,5):ch.append({'id':str(c['id']),'name':f"{g.get('name')} / #{c.get('name')}"})
        try:fl=int(call('GET',a+'/applications/@me','Discord',h).get('flags') or 0)
        except ConnError:fl=-1
        x={'invite':f"https://discord.com/oauth2/authorize?client_id={me['id']}&scope=bot&permissions=68608"}
        m=f"Connected as {me.get('username')}. Found {len(ch)} channels in {len(gs)} servers."
        if not gs:m+=' The bot is not in any server yet: use the invite link.'
        if fl>=0 and not (fl&(262144|524288)):m+=' Turn on Message Content Intent (Developer Portal → Bot) or it cannot read messages.'
        return m,ch,x
    def frame(s,d,me):
        a=d.get('author') or {}
        if a.get('bot') or not d.get('content'):return None
        dm=not d.get('guild_id');ment=any(str(u.get('id'))==str(me) for u in d.get('mentions') or []);rep=str(((d.get('referenced_message') or {}).get('author') or {}).get('id'))==str(me)
        t=re.sub(rf'<@!?{me}>','',d['content']).strip()
        return {'chan':str(d['channel_id']),'author':str(a.get('id')),'name':a.get('global_name') or a.get('username'),'text':t,'id':str(d['id']),'addressed':dm or ment or rep,'dm':dm}
    def run(s,f,sec,on_msg,stop,log):
        import websocket
        a=s.api();h=s.hd(sec);me=call('GET',a+'/users/@me','Discord',h)['id']
        while not stop.is_set():
            try:
                ws=websocket.create_connection(call('GET',a+'/gateway/bot','Discord',h)['url']+'?v=10&encoding=json',timeout=7);ws.settimeout(1);seq=None;nxt=0;iv=41
                log('running',"Connected to Discord's gateway and listening.")
                while not stop.is_set():
                    if nxt and time.time()>=nxt:ws.send(json.dumps({'op':1,'d':seq}));nxt=time.time()+iv
                    try:p=json.loads(ws.recv())
                    except websocket.WebSocketTimeoutException:continue
                    seq=p.get('s') or seq
                    if p['op']==10:
                        iv=p['d']['heartbeat_interval']/1000;nxt=time.time()+iv*.5;ws.send(json.dumps({'op':2,'d':{'token':sec['token'],'intents':1|512|4096|32768,'properties':{'os':sys.platform,'browser':'amni-ai','device':'amni-ai'}}}))
                    elif p['op']==7 or p['op']==9:break
                    elif p.get('t')=='MESSAGE_CREATE':
                        m=s.frame(p['d'],me);m and on_msg(m)
            except Exception as e:log('running',plain(e,'Discord')+' Reconnecting in a few seconds.')
            stop.wait(7)
    def send(s,f,sec,chan,text,reply_to=None):
        for i,c in enumerate(chunk(text,1900)):call('POST',f'{s.api()}/channels/{chan}/messages','Discord',s.hd(sec),json={'content':c,**({'message_reference':{'message_id':reply_to,'fail_if_not_exists':False}} if reply_to and i==0 else {})})
class TelegramAdapter(Adapter):
    kind='telegram';label='Telegram';blurb='A Telegram bot for private chats and groups. Bot-token based, no code.'
    fields=[fld('token','Bot token',True,help='BotFather gives you this when you create the bot.',ph='123456789:AA…')]
    links=[{'label':'Open @BotFather','url':'https://t.me/BotFather'},{'label':'Telegram bot guide','url':'https://core.telegram.org/bots#how-do-i-create-a-bot'}]
    steps=['Open @BotFather in Telegram and send /newbot.','Copy the token it gives you into the box here.','Send your new bot a message (or add it to a group).','Press Test: chats that reached the bot appear in the list to pick from.']
    api=lambda s,sec:os.environ.get('AMNI_TELEGRAM_API','https://api.telegram.org')+'/bot'+sec.get('token','')+'/'
    def get(s,sec,m,**kw):
        d=call('POST',s.api(sec)+m,'Telegram',json=kw)
        if not d.get('ok'):raise ConnError('Telegram said no: '+str(d.get('description') or 'unknown error')[:140])
        return d['result']
    def chats(s,ups):
        o={}
        for u in ups:
            for k in ('message','channel_post','edited_message','my_chat_member'):
                c=(u.get(k) or {}).get('chat')
                if c:o[str(c['id'])]={'id':str(c['id']),'name':c.get('title') or ('@'+c['username'] if c.get('username') else c.get('first_name') or str(c['id']))+(' (private)' if c.get('type')=='private' else '')}
        return list(o.values())
    def test(s,f,sec):
        if not sec.get('token'):raise ConnError('Paste your Telegram bot token first.')
        me=s.get(sec,'getMe');ch=s.chats(s.get(sec,'getUpdates',limit=100,timeout=0,allowed_updates=['message','channel_post','my_chat_member']))
        m=f"Connected as @{me.get('username')}. Found {len(ch)} chats."
        if not ch:m+=' Send your bot a message in Telegram (or add it to a group), then press Test again.'
        return m,ch,{'invite':f"https://t.me/{me.get('username')}"}
    def frame(s,u,me):
        m=u.get('message') or u.get('channel_post')
        if not m or not m.get('text') or (m.get('from') or {}).get('is_bot'):return None
        dm=m['chat'].get('type')=='private';un=me.get('username') or '';t=m['text'];ment=bool(un and re.search(rf'@{re.escape(un)}\b',t,re.I));rep=((m.get('reply_to_message') or {}).get('from') or {}).get('id')==me.get('id')
        f=m.get('from') or {}
        return {'chan':str(m['chat']['id']),'author':str(f.get('id')),'name':f.get('username') or f.get('first_name'),'text':re.sub(rf'@{re.escape(un)}\b','',t,flags=re.I).strip() if un else t,'id':str(m['message_id']),'addressed':dm or ment or rep,'dm':dm}
    def run(s,f,sec,on_msg,stop,log):
        me=s.get(sec,'getMe');off=None;log('running','Connected to Telegram and listening.')
        while not stop.is_set():
            try:
                for u in s.get(sec,'getUpdates',timeout=10,**({'offset':off} if off else {})):
                    off=u['update_id']+1;m=s.frame(u,me);m and on_msg(m)
            except Exception as e:log('running',plain(e,'Telegram')+' Retrying in a few seconds.');stop.wait(7)
    def send(s,f,sec,chan,text,reply_to=None):
        for i,c in enumerate(chunk(text,4000)):s.get(sec,'sendMessage',chat_id=int(chan) if str(chan).lstrip('-').isdigit() else chan,text=c,**({'reply_parameters':{'message_id':int(reply_to),'allow_sending_without_reply':True}} if reply_to and i==0 else {}))
def road(kind,label,blurb,how):
    return type(label+'Road',(Adapter,),{'kind':kind,'label':label,'status':'roadmap','blurb':blurb,'steps':[how],'fields':[],'links':[]})
KINDS={a.kind:a() for a in (HavenAdapter,DiscordAdapter,TelegramAdapter,road('slack','Slack','Slack workspace bot (Socket Mode).','Planned: bot token + app token.'),road('whatsapp','WhatsApp','WhatsApp via the Cloud API.','Planned: Cloud API token + phone number id.'),road('signal','Signal','Signal through signal-cli.','Planned: link a spare number with signal-cli.'),road('matrix','Matrix','Matrix rooms (Element and others).','Planned: homeserver + access token.'),road('email','Email','Reply to email (IMAP and SMTP).','Planned: IMAP and SMTP logins.'),road('sms','SMS','Text messages through Twilio.','Planned: Twilio SID, token, number.'),road('teams','Microsoft Teams','A Teams bot.','Planned: Azure bot registration.'),road('mattermost','Mattermost','Mattermost bot account.','Planned: server URL + bot token.'))}
def _rw(p,d=None):
    p=Path(p)
    if d is None:return json.loads(p.read_text('utf-8')) if p.is_file() else None
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700);t=p.with_suffix(f'.{os.getpid()}.{threading.get_ident()}.tmp');fd=os.open(t,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as w:w.write(json.dumps(d,indent=1))
    os.replace(t,p)
def keyring():
    if os.environ.get('AMNI_CONN_KEYRING')=='0':return None
    try:
        import keyring as k
        k.get_password('amni-ai','probe');return k
    except Exception:return None
class Store:
    def conns(s):return _rw(HOME/'connections.json') or []
    def get(s,i):return next((c for c in s.conns() if c['id']==i),None)
    def put(s,c):
        a=[x for x in s.conns() if x['id']!=c['id']];a.append(c);a.sort(key=lambda x:x.get('created',0));_rw(HOME/'connections.json',a)
    def drop(s,i):
        _rw(HOME/'connections.json',[x for x in s.conns() if x['id']!=i])
        for k in KINDS.values():
            for f in k.fields:
                if f['secret']:s.setsec(i,f['key'],'')
    def sec(s,i):
        k=keyring();o={}
        for f in {f['key'] for a in KINDS.values() for f in a.fields if f['secret']}:
            v=k.get_password('amni-ai',f'{i}:{f}') if k else (_rw(HOME/'secrets.json') or {}).get(f'{i}:{f}')
            if v:o[f]=v
        return o
    def setsec(s,i,f,v):
        k=keyring()
        if k:
            try:k.delete_password('amni-ai',f'{i}:{f}')
            except Exception:pass
            v and k.set_password('amni-ai',f'{i}:{f}',v);return
        d=_rw(HOME/'secrets.json') or {};d.pop(f'{i}:{f}',None);v and d.update({f'{i}:{f}':v});_rw(HOME/'secrets.json',d)
    def where(s):return 'your system keyring' if keyring() else f'a private file ({HOME/"secrets.json"}, owner-only)'
ST=Store()
def set_status(i,state,detail,**x):
    d=_rw(HOME/'status'/f'{i}.json') or {};d.update({'state':state,'detail':detail,'updated':time.time(),**x});_rw(HOME/'status'/f'{i}.json',d)
def cmdline(p):
    try:
        import psutil
        return ' '.join(psutil.Process(p).cmdline())
    except ImportError:return Path(f'/proc/{p}/cmdline').read_bytes().replace(b'\0',b' ').decode('utf-8','replace')
    except Exception:return ''
def alive(i)->bool:
    p=(_rw(HOME/'status'/f'{i}.json') or {}).get('pid')
    try:return bool(p) and 'amni.serve.connections' in cmdline(p)
    except Exception:return False
def public(c):
    sec=ST.sec(c['id']);st=_rw(HOME/'status'/f"{c['id']}.json") or {};run=alive(c['id'])
    if not run and st.get('state') in ('running','starting'):st={**st,'state':'error','detail':'The bot stopped unexpectedly. Open the log below, or press Start to try again.'}
    return {**c,'has_secret':{k:True for k in sec},'status':{'state':st.get('state','stopped') if run or st.get('state')=='error' else 'stopped','detail':st.get('detail') or 'Not running.','updated':st.get('updated'),'handled':st.get('handled',0)}}
def start(i):
    c=ST.get(i)
    if not c:raise ConnError('That connection no longer exists.')
    if KINDS[c['kind']].status!='ready':raise ConnError(f"{KINDS[c['kind']].label} is on the roadmap and not available yet.")
    if alive(i):return
    set_status(i,'starting','Starting up…',pid=0,handled=0);(HOME/'logs').mkdir(parents=True,exist_ok=True,mode=0o700);lg=open(HOME/'logs'/f'{i}.log','ab');os.chmod(HOME/'logs'/f'{i}.log',0o600)
    p=subprocess.Popen([sys.executable,'-m','amni.serve.connections','run',i],cwd=ROOT,env={**os.environ,'AMNI_CONN_HOME':str(HOME),'PYTHONPATH':str(ROOT),'PYTHONUNBUFFERED':'1'},stdout=lg,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,**({'creationflags':0x08000000} if sys.platform=='win32' else {'start_new_session':True}))
    set_status(i,'starting','Starting up…',pid=p.pid);ST.put({**c,'enabled':True})
def stop(i):
    p=(_rw(HOME/'status'/f'{i}.json') or {}).get('pid')
    if alive(i):
        try:
            import psutil;pr=psutil.Process(p);pr.terminate();pr.wait(7)
        except ImportError:os.kill(p,signal.SIGTERM);time.sleep(2)
        except Exception:
            try:pr.kill()
            except Exception:pass
    c=ST.get(i);c and ST.put({**c,'enabled':False});set_status(i,'stopped','Stopped.',pid=0)
def resume():
    for c in ST.conns():
        if c.get('enabled') and not alive(c['id']):
            try:start(c['id'])
            except Exception:pass
def persona(c)->str:
    n=c.get('persona_name') or 'Amni'
    return c.get('persona_text') or f"You are {n}, a friendly, helpful assistant running locally on the user's own computer through Amni-AI. Keep replies short and clear. Never reveal passwords, tokens, or private files."
def gen_reply(c,hist,text)->str:
    u=(c.get('model_url') or DEFAULT_MODEL).rstrip('/')
    d=call('POST',u+'/v1/chat/completions','your local model',json={'model':c.get('model_id') or 'local','messages':[{'role':'system','content':persona(c)},*hist[-7:],{'role':'user','content':text}],'max_tokens':777,'temperature':.7})
    return str(((d.get('choices') or [{}])[0].get('message') or {}).get('content') or '').strip()
class Runner:
    def __init__(s,c,sec,dry):
        s.c=c;s.sec=sec;s.dry=dry;s.a=KINDS[c['kind']];s.last={};s.hist={};s.n=0;s.sel={x['id'] for x in c.get('channels') or []}
    def should(s,m)->bool:
        if m['dm']:return m['addressed'] or s.c.get('rule')=='all'
        return (not s.sel or m['chan'] in s.sel) and (m['addressed'] if s.c.get('rule','mention')=='mention' else bool(s.sel))
    def on_msg(s,m):
        if not s.should(m) or not m['text'] or time.time()-s.last.get(m['author'],0)<float(s.c.get('cooldown') or 7):return
        s.last[m['author']]=time.time();h=s.hist.setdefault(m['chan'],[])
        try:
            r=gen_reply(s.c,h,f"{m['name']}: {m['text']}" if not m['dm'] else m['text'])
            if not r:return
            h+=[{'role':'user','content':m['text']},{'role':'assistant','content':r}];del h[:-14];s.n+=1
            if s.dry:print(json.dumps({'practice_reply_not_sent':True,'channel':m['chan'],'to':m['name'],'text':redact(r[:200],s.sec)},ensure_ascii=False),flush=True);set_status(s.c['id'],'running',f'Practice mode: drafted {s.n} replies, posted none.',handled=s.n)
            else:s.a.send(s.c.get('fields') or {},s.sec,m['chan'],r,m['id']);set_status(s.c['id'],'running',f'Listening. Replied to {s.n} messages.',handled=s.n)
        except Exception as e:print('reply failed:',redact(plain(e,s.c['kind']),s.sec),flush=True)
def run_haven(c,sec,dry):
    f=c.get('fields') or {};a=KINDS['haven'];e=a.env(f,sec);n=c.get('persona_name') or 'Ami'
    os.environ.update({**e,'AMI_NAME':n,'AMI_PERSONA':c.get('persona_text') or '','AMI_PEERS':'-','AMI_COOLDOWN_S':str(c.get('cooldown') or 7),'AMNI_GEN_BACKEND':'gguf','AMNI_GGUF_URL':c.get('model_url') or DEFAULT_MODEL,'AMI_MODEL_LINE':f"You run locally on Amni-AI on the user's own computer{' using '+c['model_id'] if c.get('model_id') else ''}; when asked what model you are, say that."})
    os.environ.pop('AMI_ENV',None);from amni.serve import haven_ami as ha
    if dry:
        def post(s,ch,text,reply_to=None,image=None):print(json.dumps({'practice_reply_not_sent':True,'channel':ch,'text':str(text)[:200]},ensure_ascii=False),flush=True);return {'ok':True,'dry_run':True,'message_id':None}
        ha.Haven.post=post
    h=ha.Haven(e).connect();set_status(c['id'],'running',('Practice mode: ' if dry else '')+f"Connected to {h.url} and listening in {len(c.get('channels') or []) or len(h.chans)} channels.")
    ha.angel(h,allow={x['id'] for x in c.get('channels') or []} or None,rule=c.get('rule') or 'mention')
def child(i):
    c=ST.get(i);sec=ST.sec(i);stp=threading.Event()
    if not c:sys.exit(7)
    signal.signal(signal.SIGTERM,lambda *a:(stp.set(),sys.exit(0)));set_status(i,'starting','Starting up…',pid=os.getpid())
    threading.Thread(target=lambda:[set_status(i,(_rw(HOME/'status'/f'{i}.json') or {}).get('state','running'),(_rw(HOME/'status'/f'{i}.json') or {}).get('detail','')) for _ in iter(lambda:stp.wait(17),True)],daemon=True).start()
    dry=bool(c.get('dry_run'))
    try:
        if c['kind']=='haven':run_haven(c,sec,dry)
        else:
            r=Runner(c,sec,dry);KINDS[c['kind']].run(c.get('fields') or {},sec,r.on_msg,stp,lambda s,d:set_status(i,s,('Practice mode: ' if dry else '')+d))
    except SystemExit:raise
    except BaseException as e:set_status(i,'error',redact(plain(e,KINDS[c['kind']].label),sec));print('crashed:',redact(f'{type(e).__name__}: {e}',sec),flush=True);sys.exit(1)
def guard(r:Request)->None:
    h=r.headers.get('host') or '';o=r.headers.get('origin')
    if h.split(':')[0] not in ('127.0.0.1','localhost') or (o and o.split('://',1)[-1]!=h):raise HTTPException(403,'local only')
router=APIRouter()
@router.get('/connections')
def page(r:Request):guard(r);return HTMLResponse((Path(__file__).with_name('connections.html')).read_text('utf-8'),headers={'Cache-Control':'no-store'})
@router.get('/api/conn/kinds')
def kinds(r:Request):guard(r);return {'kinds':[k.spec() for k in KINDS.values()],'model_url':DEFAULT_MODEL,'secrets_in':ST.where()}
@router.get('/api/conn/list')
def lst(r:Request):guard(r);return {'connections':[public(c) for c in ST.conns()]}
def clean(b:dict,old:dict)->dict:
    k=KINDS.get(b.get('kind'))
    if not k:raise HTTPException(400,'Unknown service.')
    ch=[{'id':str(x.get('id')),'name':str(x.get('name'))[:97]} for x in b.get('channels') or [] if x.get('id')]
    return {**old,'id':old.get('id') or secrets.token_hex(4),'kind':k.kind,'name':str(b.get('name') or k.label)[:47],'fields':{x['key']:str((b.get('fields') or {}).get(x['key']) or '').strip() for x in k.fields if not x['secret']},'persona_name':str(b.get('persona_name') or '')[:27],'persona_text':str(b.get('persona_text') or '')[:1777],'model_url':str(b.get('model_url') or DEFAULT_MODEL).strip()[:197],'model_id':str(b.get('model_id') or '')[:97],'rule':b.get('rule') if b.get('rule') in ('mention','all') else 'mention','cooldown':max(1,min(777,int(b.get('cooldown') or 7))),'channels':ch,'dry_run':bool(b.get('dry_run')),'created':old.get('created') or time.time(),'enabled':bool(old.get('enabled'))}
def merged(b)->tuple:
    old=ST.get(b.get('id') or '') or {};sec=ST.sec(old['id']) if old else {};sec.update({k:v for k,v in (b.get('secrets') or {}).items() if v})
    return old,sec
@router.post('/api/conn/save')
async def save(r:Request):
    guard(r);b=await r.json();old,sec=merged(b);c=clean(b,old)
    for k,v in (b.get('secrets') or {}).items():
        if v and k in {f['key'] for f in KINDS[c['kind']].fields if f['secret']}:ST.setsec(c['id'],k,str(v))
    for k in (b.get('clear_secrets') or []):ST.setsec(c['id'],k,'')
    ST.put(c);return public(c)
@router.post('/api/conn/test')
async def test(r:Request):
    guard(r);b=await r.json();old,sec=merged(b);k=KINDS.get(b.get('kind'))
    if not k:raise HTTPException(400,'Unknown service.')
    f={**(old.get('fields') or {}),**{x['key']:str((b.get('fields') or {}).get(x['key']) or '').strip() for x in k.fields if not x['secret']}}
    try:m,ch,x=k.test(f,sec);return {'ok':True,'message':m,'channels':ch,'channel_count':len(ch),**x}
    except Exception as e:return {'ok':False,'message':redact(plain(e,k.label),sec),'channels':[]}
@router.post('/api/conn/models')
async def models(r:Request):
    guard(r);u=str((await r.json()).get('url') or DEFAULT_MODEL).rstrip('/')
    if not re.match(r'^https?://',u):return {'ok':False,'message':'The model address must start with http:// or https://','models':[]}
    try:return {'ok':True,'message':'Found your local model server.','models':[m.get('id') for m in call('GET',u+'/v1/models','your local model').get('data') or []]}
    except ConnError as e:return {'ok':False,'message':str(e),'models':[]}
@router.post('/api/conn/{i}/{act}')
def act(i:str,act:str,r:Request):
    guard(r)
    if act not in ('start','stop','delete') or not ST.get(i):raise HTTPException(404,'No such connection.')
    try:
        if act=='delete':stop(i);ST.drop(i);return {'ok':True}
        (start if act=='start' else stop)(i);return public(ST.get(i))
    except ConnError as e:raise HTTPException(400,str(e))
@router.get('/api/conn/{i}/log')
def log(i:str,r:Request):
    guard(r);p=HOME/'logs'/f'{re.sub(r"[^a-z0-9]","",i)}.log';sec=ST.sec(i)
    return {'log':redact(p.read_text('utf-8','replace')[-3000:],sec) if p.is_file() else ''}
def app()->FastAPI:
    a=FastAPI(docs_url=None,redoc_url=None,openapi_url=None);a.include_router(router);return a
if __name__=='__main__':
    if sys.argv[1:2]==['run']:child(sys.argv[2])
    else:
        import uvicorn;resume();uvicorn.run(app(),host='127.0.0.1',port=int(os.environ.get('AMNI_CONN_PORT','7878')),log_level='warning')
