import re,threading,time
CTX=threading.local()
OWNER_ID=10
WAIT_S=10
CHAN_S=30
HOUR_N=7
HOUR_S=3600
_CH={};_HR={}
_ASK=re.compile(r'(?i)(?:\byou try\b|\btry (?:it|that|one|again)\b|\byour turn\b|\bhave a go\b|\bgo ahead\b|\bnow you\b|\bplay\b|\bgo (?:fish|mine|hunt)\b|\bspin\b(?:\s+the\s+wheel)?|\b(?:free|paid)\s+wheel\b|\bbet\b|\binteract with (?:it|them|him|her|havoc|(?:the\s+)?(?:bot|game|wheel))\b|\bdo (?:it|them) yourself\b|\bdo it\b|\brun (?:the |those |these )?(?:commands?|it|them)\b|\byou (?:do|run|play) (?:it|them|yourself)\b|\basking you to (?:do|run|play|interact)\b|^\s*\?(?:fish|mine|daily|wheel|spin|bet|money|balance)\b)')
_GIFT={'give','zelle','gift'}
_ALIAS={'spin':'wheel','bank':'money','balance':'money','stats':'money','zelle':'give','gift':'give','leaderboard':'top','charms':'charm'}
_FREE={'help':r'$','cat':r'$','dog':r'$','fox':r'$','duck':r'$','funfact':r'$','dadjoke':r'$','advice':r'$','pokemon':r'(?:\s+\S+)?$','fish':r'$','mine':r'$','daily':r'$','charm':r'(?:\s+(?:list|\S+))?$','value':r'\s+\S+$','top':r'$','gdp':r'$','money':r'(?:\s+extra)?(?:\s+@?\S+)?$','wheel':r'(?:\s+(?:free|paid|buy))?$','bet':r'(?:\s+record(?:\s+@?\S+)?)?$|(?:\s+(?:coin|rps|dice|wheel)\s+(?:all|\d+))$'}
_REAL={'help','cat','dog','fox','duck','funfact','dadjoke','advice','pokemon','fish','mine','hunt','crew','money','bank','balance','stats','sell','give','zelle','gift','safe','shop','gdp','daily','lottery','hangman','top','leaderboard','bet','blowup','explode','boom','id','cooldown','botchannel','energy','remote','pfp','status','console','delete','wheel','spin','charm','charms','value','remind','reminder','snooze','keys','link'}
_FAKE=re.compile(r'(?i)\?([a-z]+)(?:\s+([a-z]+))?')
_NOSUB={('wheel','odds'),('wheel','help'),('spin','odds'),('spin','help')}
def invented(text:str,question:str='')->str:
    bad=[]
    for m in _FAKE.finditer(text or ''):
        name=m.group(1).lower();sub=(m.group(2) or '').lower()
        if name not in _REAL:bad.append('?'+name+((' '+sub) if sub else ''))
        elif (name,sub) in _NOSUB:bad.append('?'+name+' '+sub)
    return '' if not bad else 'These Havoc commands do not exist for players: '+', '.join(dict.fromkeys(bad))+'. Real ones include ?help, ?fish, ?mine, ?daily, ?wheel, ?wheel free, ?wheel paid and ?bet. There is no ?wheel help or ?wheel odds.'
def asked(text:str,owner=None)->bool:
    t=str(text or '').strip()
    return bool(_ASK.search(t) or ((owner if owner is not None else is_owner()) and re.search(r'(?i)\b(?:give|zelle|gift)\b',t)))
def bind(h,ch,m,owner=False)->None:
    CTX.haven=h;CTX.channel=str(ch or '');CTX.msg=str((m or {}).get('content') or '');CTX.user_id=(m or {}).get('user_id');CTX.owner=bool(owner)
def priors(ctx,m,rcc='')->list:
    mid=(m or {}).get('id')
    return [x.get('text') or '' for x in (ctx or []) if x.get('id')!=mid]+([rcc] if rcc else [])
def is_owner()->bool:
    if bool(getattr(CTX,'owner',False)):return True
    u=getattr(CTX,'user_id',None)
    try:
        from amni.serve import ami_memory as am
        if am.OWNER.get():return True
        oid=am.owner_id() or OWNER_ID
    except Exception:oid=OWNER_ID
    return str(u or '')==str(oid) and str(u or '') not in ('','0','None')
def pick(text:str)->str:
    t=str(text or '').lower()
    if re.search(r'\bbet\b',t):return '?bet'
    if re.search(r'\b(?:paid\s+wheel|wheel\s+paid|\bbuy\b)',t):return '?wheel paid'
    if re.search(r'\b(?:free\s+wheel|wheel\s+free|\bspin\b)',t):return '?wheel free'
    if re.search(r'\b(?:mine|mining|pyrite|pickaxe)\b',t):return '?mine'
    if re.search(r'\bdaily\b',t):return '?daily'
    if re.search(r'\b(?:balance|money|stats)\b',t):return '?money'
    return '?fish'
def _norm(cmd:str)->str:
    t=re.sub(r'\s+',' ',str(cmd or '').strip().strip('`'))
    if t.startswith('?'):t=t[1:]
    return '?'+t.lower().strip()
def resolve(cmd:str,owner:bool=False):
    t=_norm(cmd)
    if t=='?':return '', 'Name a Havoc command such as ?fish, ?mine, ?daily, ?wheel, ?wheel paid or ?bet.'
    word,*rest=t[1:].split(' ');name=_ALIAS.get(word,word);args=' '.join(rest);pat=_FREE.get(name)
    if name in _GIFT or word in _GIFT:
        if not owner:return '', 'Transfers and gifts (?give, ?zelle, ?gift) are blocked unless Anthony asks in this message.'
        if not args:return '', 'Usage: ?give <user> <amount|item>.'
        return '?'+word+(' '+args if args else ''), ''
    if pat is None:return '', f'`?{word}` is not an allowed Havoc command. Allowed: fish, mine, daily, wheel (free or paid), bet, money/balance/stats, help, charm, value, top, gdp, and the free fun commands (cat, dog, fox, duck, funfact, dadjoke, advice, pokemon). Transfers need the owner.'
    if not re.fullmatch(pat,(' '+args if args else '')):return '', f'`{t}` is not allowed. For ?{name}, use a free or self-play form (for example ?wheel, ?wheel free, ?wheel paid, ?bet coin 100). Transfers of items or cash to other users are blocked.'
    return '?'+name+(' '+args if args else ''), ''
def reset()->None:_CH.clear();_HR.clear()
def _bot()->str:
    try:
        from amni.serve import haven_ami as ha;return (ha.name() or 'ami').lower()
    except Exception:return 'ami'
def rate(bot:str,ch:str,now:float=0.0)->str:
    now=now or time.time();key=(bot,str(ch));last=_CH.get(key,0)
    if now-last<CHAN_S:return f'Rate limit: wait {int(CHAN_S-(now-last))+1}s before another Havoc command in this channel.'
    hits=[t for t in _HR.get(bot,[]) if now-t<HOUR_S]
    if len(hits)>=HOUR_N:return f'Rate limit: {HOUR_N} Havoc commands per hour for this bot.'
    return ''
def stamp(bot:str,ch:str,now:float=0.0)->None:
    now=now or time.time();_CH[(bot,str(ch))]=now;_HR[bot]=[t for t in _HR.get(bot,[]) if now-t<HOUR_S]+[now]
def _txt(m)->str:return re.sub(r'\s+',' ',str((m or {}).get('content') or (m or {}).get('text') or '')).strip()
def _one(cmd:str,m)->str:
    t=_txt(m)
    return f'Posted `{cmd}`, but Havoc did not reply within {WAIT_S}s.' if not t else f'Havoc: {t[:277]}'
def play(command:str='',channel:str='')->str:
    msg=str(getattr(CTX,'msg','') or '')
    if not asked(msg):return 'play_havoc only runs when the CURRENT message asks to play. Do not copy another bot or invent commands such as hc file.js. Tell the user to ask you to play.'
    ch=str(channel or getattr(CTX,'channel','') or '')
    if not ch:return 'play_havoc needs a channel.'
    cmd,err=resolve(str(command or '').strip() or pick(msg),is_owner())
    if err:return err
    bot=_bot();lim=rate(bot,ch)
    if lim:return lim
    h=getattr(CTX,'haven',None)
    if h is None:
        from amni.serve import haven_ami as ha;h=ha.client()
    try:
        code=str((h.channel(ch) or {}).get('code') or ch)
        with h.cv:h.box.pop('from:'+code+':havoc',None)
    except Exception:code=ch
    r=h.post(ch,cmd);mid=(r or {}).get('message_id') if isinstance(r,dict) else None;stamp(bot,ch)
    wait=getattr(h,'wait_from',None)
    m=wait(ch,'havoc',reply_to=mid,t=WAIT_S) if callable(wait) else None
    return _one(cmd,m)
