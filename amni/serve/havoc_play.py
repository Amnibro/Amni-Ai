import re,threading,time
CTX=threading.local()
OWNER_ID=10
WAIT_S=10
_ASK=re.compile(r'(?i)(?:\byou try\b|\btry (?:it|that|one|again)\b|\byour turn\b|\bhave a go\b|\bgo ahead\b|\bnow you\b|\bplay\b|\bgo (?:fish|mine|hunt)\b|\bspin\b(?:\s+the\s+wheel)?|\b(?:free|paid)\s+wheel\b|\bbet\b|\binteract with (?:it|them|him|her|havoc|(?:the\s+)?(?:bot|game|wheel))\b|\bdo (?:it|them) yourself\b|\bdo it\b|\brun (?:the |those |these )?(?:commands?|it|them)\b|\byou (?:do|run|play) (?:it|them|yourself)\b|\basking you to (?:do|run|play|interact)\b|\bcheck (?:your|ur|the) (?:balance|money|stats|wallet)\b|\bhow much (?:money |cash |coins? )?(?:do )?(?:you|u) (?:have|got)\b|\buse (?:the |a |your )?(?:free|paid) (?:wheel|spin)|^\s*\?(?:fish|mine|daily|wheel|spin|bet|money|balance|stats)\b)')
_GIFT={'give','zelle','gift'}
_ALIAS={'spin':'wheel','bank':'money','balance':'money','stats':'money','zelle':'give','gift':'give','leaderboard':'top','charms':'charm'}
_FREE={'help':r'(?:\s+\??[a-z]{2,17})?$','cat':r'$','dog':r'$','fox':r'$','duck':r'$','funfact':r'$','dadjoke':r'$','advice':r'$','pokemon':r'(?:\s+\S+)?$','fish':r'$','mine':r'$','daily':r'$','charm':r'(?:\s+(?:list|\S+))?$','value':r'\s+\S+$','top':r'$','gdp':r'$','money':r'(?:\s+extra)?(?:\s+@?\S+)?$','wheel':r'(?:\s+(?:free|paid|buy))?$','bet':r'(?:\s+record(?:\s+@?\S+)?)?$|(?:\s+(?:coin|rps|dice|wheel)\s+(?:all|\d+))$'}
_REAL={'help','cat','dog','fox','duck','funfact','dadjoke','advice','pokemon','fish','mine','hunt','crew','money','bank','balance','stats','sell','give','zelle','gift','safe','shop','gdp','daily','lottery','hangman','top','leaderboard','bet','blowup','explode','boom','id','cooldown','botchannel','energy','remote','pfp','status','console','delete','wheel','spin','charm','charms','value','remind','reminder','snooze','keys','link'}
_FAKE=re.compile(r'(?i)\?([a-z]+)(?:\s+([a-z]+))?')
_NOSUB={('wheel','odds'),('wheel','help'),('spin','odds'),('spin','help')}
def invented(text:str,question:str='')->str:
    bad=[]
    for m in _FAKE.finditer(text or ''):
        name=m.group(1).lower();sub=(m.group(2) or '').lower()
        if name not in _REAL|_learned():bad.append('?'+name+((' '+sub) if sub else ''))
        elif (name,sub) in _NOSUB:bad.append('?'+name+' '+sub)
    return '' if not bad else 'These Havoc commands do not exist for players: '+', '.join(dict.fromkeys(bad))+'. Real ones include ?help, ?fish, ?mine, ?daily, ?wheel, ?wheel free, ?wheel paid and ?bet. There is no ?wheel help or ?wheel odds.'
def asked(text:str,owner=None)->bool:
    t=str(text or '').strip()
    return bool(_ASK.search(t) or ((owner if owner is not None else is_owner()) and re.search(r'(?i)\b(?:give|zelle|gift)\b',t)))
def bind(h,ch,m,owner=False)->None:
    CTX.haven=h;CTX.channel=str(ch or '');CTX.msg=str((m or {}).get('content') or '');CTX.user_id=(m or {}).get('user_id');CTX.owner=bool(owner);CTX.outs=[];CTX.failed={}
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
    if re.search(r'\b(?:free\s+(?:wheel|spin)|wheel\s+free|\bspin\b|\bwheel\b)',t):return '?wheel free'
    if re.search(r'\b(?:mine|mining|pyrite|pickaxe)\b',t):return '?mine'
    if re.search(r'\bdaily\b',t):return '?daily'
    if re.search(r'\b(?:balance|money|stats|wallet|how much)\b',t):return '?money'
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
    if pat is None and name in _learned():pat=r'$'
    if pat is None:return '', f'`?{word}` is not an allowed Havoc command. Allowed: fish, mine, daily, wheel (free or paid), bet, money/balance/stats, help, charm, value, top, gdp, and the free fun commands (cat, dog, fox, duck, funfact, dadjoke, advice, pokemon). Transfers need the owner.'
    if not re.fullmatch(pat,(' '+args if args else '')):return '', f'`{t}` is not allowed. For ?{name}, use a free or self-play form (for example ?wheel, ?wheel free, ?wheel paid, ?bet coin 100). Transfers of items or cash to other users are blocked.'
    return '?'+name+(' '+args if args else ''), ''
def _learned()->set:
    try:
        from amni.serve import havoc_agent as _ha;return _ha.learned()
    except Exception:return set()
def reset()->None:CTX.outs=[];CTX.failed={}
def _bot()->str:
    try:
        from amni.serve import haven_ami as ha;return (ha.name() or 'ami').lower()
    except Exception:return 'ami'
def _txt(m)->str:return re.sub(r'\s+',' ',str((m or {}).get('content') or (m or {}).get('text') or '')).strip()
_HINT=re.compile(r'(?i)\buse\s+`?(\?[a-z]+(?:\s+(?:free|paid|buy|record))?)`?')
_BAD=re.compile(r'(?i)\b(?:still have|use \?|cooldown|wait|try again|can(?:no|\')t|not enough|already|you need|invalid|unknown command)')
_GIST=re.compile(r'(?i)\b(won|got|caught|mined|landed on|earned|lost|received|found|have|has)\b\s*([^.!\n]{1,97})')
_SELF=re.compile(r'(?im)^\s*(?:\[\d+\]\s*)?(?:[\w.-]+:\s*)?`?(\?[a-z]+(?:\s+[a-z0-9@]+){0,2})`?\s*$')
_DENY=re.compile(r"(?i)\b(?:i )?(?:do not|don't|dont) have (?:a |an |my own )?(?:user )?account\b|\bi can(?:no|')t (?:play|run|use) (?:havoc|it|that|commands)")
def _send(h,ch,cmd)->str:
    try:
        code=str((h.channel(ch) or {}).get('code') or ch)
        with h.cv:h.box.pop('from:'+code+':havoc',None)
    except Exception:pass
    r=h.post(ch,cmd);mid=(r or {}).get('message_id') if isinstance(r,dict) else None
    wait=getattr(h,'wait_from',None)
    t=_txt(wait(ch,'havoc',reply_to=mid,t=WAIT_S) if callable(wait) else None)
    getattr(CTX,'outs',[]).append({'cmd':cmd,'text':t})
    if not t or _BAD.search(t):CTX.failed=getattr(CTX,'failed',{});CTX.failed[cmd]=t or 'no reply'
    return t
def play(command:str='',channel:str='')->str:
    msg=str(getattr(CTX,'msg','') or '')
    if not asked(msg):return 'play_havoc only runs when the CURRENT message asks to play. Do not copy another bot or invent commands such as hc file.js. Tell the user to ask you to play.'
    ch=str(channel or getattr(CTX,'channel','') or '')
    if not ch:return 'play_havoc needs a channel.'
    nm=_norm(command)[1:].split(' ')[0]
    want=pick(msg) if not getattr(CTX,'outs',None) and not (nm and re.search(r'\b'+re.escape(nm),msg,re.I)) and re.search(r'(?i)\b(?:free|paid|buy|bet|mine|daily|balance|money|stats|how much|fish)\b',msg) else ''
    cmd,err=resolve(want or str(command or '').strip() or pick(msg),is_owner())
    if err:return err
    if cmd=='?wheel paid' and not re.search(r'(?i)\b(?:paid|buy)\b',msg):cmd='?wheel free'
    bad=(getattr(CTX,'failed',None) or {}).get(cmd)
    if bad:return f'You already ran `{cmd}` and it did not work (Havoc: {bad[:177]}). Do not repeat it; pick a different command or stop.'
    h=getattr(CTX,'haven',None)
    if h is None:
        from amni.serve import haven_ami as ha;h=ha.client()
    t=_send(h,ch,cmd);ran=[cmd]
    for _ in range(2):
        m=_HINT.search(t or '');nxt,e=resolve(m.group(1),is_owner()) if m else ('','x')
        if e or nxt in ran or nxt in (getattr(CTX,'failed',None) or {}):break
        t=_send(h,ch,nxt);ran.append(nxt)
    if len(ran)==1:return f'Posted `{cmd}`, but Havoc did not reply within {WAIT_S}s.' if not t else f'Havoc: {t[:277]}'
    return f"Ran `{ran[0]}`; Havoc pointed to `{ran[1]}`"+(f", then `{ran[2]}`" if len(ran)>2 else '')+f", so I ran it. Havoc: {(t or 'no reply')[:277]}"
def _gist(t:str)->str:
    m=_GIST.search(t or '')
    return (m.group(1).lower()+' '+m.group(2).strip()) if m else ''
def summary(outs:list)->str:
    if not outs:return ''
    cmds=' then '.join(f"`{o['cmd']}`" for o in outs);g=_gist(outs[-1].get('text') or '')
    return f'I ran {cmds}.'+(f' Result: {g}.' if g else (' Havoc did not reply.' if not outs[-1].get('text') else " Havoc's reply is just above."))
def _copies(a:str,outs:list)->bool:
    w=lambda x:re.findall(r"[a-z0-9']+",str(x or '').lower());g=lambda x:set(zip(*[x[i:] for i in range(4)]))
    aw=w(a);ga=g(aw)
    return bool(_HINT.search(a or '') and outs) or any(o.get('text') and (w(o['text'])==aw or (len(ga)>0 and len(ga-g(w(o['text'])))<=1 and len(ga&g(w(o['text'])))>=0.6*max(1,len(g(w(o['text'])))))) for o in outs)
def ensure(a:str,tr:list,content:str,channel:str='')->tuple:
    outs=getattr(CTX,'outs',None)
    if outs is None or not asked(content):return a,tr
    m=_SELF.search(a or '')
    if not outs:
        o=play(m.group(1) if m else '',channel);tr=list(tr or [])+[{'tool':'play_havoc','args':{'command':m.group(1) if m else ''},'chars':len(o)}]
        return (summary(outs) if outs else o),tr
    return (summary(outs) if (_copies(a,outs) or _SELF.search(a or '') or _DENY.search(a or '')) else a),tr
