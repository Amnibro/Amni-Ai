import re,threading,time
CTX=threading.local()
OWNER_ID=10
WAIT_S=10
_ASK=re.compile(r'(?i)(?:\byou try\b|\btry (?:it|that|one|again)\b|\byour turn\b|\bhave a go\b|\bgo ahead\b|\bnow you\b|\bplay\b|\bgo (?:fish|mine|hunt)\b|\bspin\b(?:\s+the\s+wheel)?|\b(?:free|paid)\s+wheel\b|\bbet\b|\binteract with (?:it|them|him|her|havoc|(?:the\s+)?(?:bot|game|wheel))\b|\bdo (?:it|them) yourself\b|\bdo it\b|\brun (?:the |those |these )?(?:commands?|it|them)\b|\byou (?:do|run|play) (?:it|them|yourself)\b|\basking you to (?:do|run|play|interact)\b|\bcheck (?:your|ur|the) (?:balance|money|stats|wallet)\b|\bhow much (?:money |cash |coins? )?(?:do )?(?:you|u) (?:have|got)\b|\buse (?:the |a |your )?(?:free|paid) (?:wheel|spin)|\bearn\b|\bkeep (?:playing|going)\b|\bcontinue playing\b|\buntil you reach\b|^\s*\?(?:fish|mine|daily|wheel|spin|bet|money|balance|stats|shop|sell)\b)')
_GIFT={'give','zelle','gift'}
_ALIAS={'spin':'wheel','bank':'money','balance':'money','stats':'money','zelle':'give','gift':'give','leaderboard':'top','charms':'charm'}
_FREE={'help':r'(?:\s+\??[a-z]{2,17})?$','cat':r'$','dog':r'$','fox':r'$','duck':r'$','funfact':r'$','dadjoke':r'$','advice':r'$','pokemon':r'(?:\s+\S+)?$','fish':r'$','mine':r'$','daily':r'$','charm':r'(?:\s+(?:list|\S+))?$','value':r'\s+\S+$','top':r'$','gdp':r'$','money':r'(?:\s+extra)?(?:\s+@?\S+)?$','wheel':r'(?:\s+(?:free|paid|buy))?$','bet':r'(?:\s+record(?:\s+@?\S+)?)?$|(?:\s+(?:coin|rps|dice|wheel)\s+(?:all|\d+))$','shop':r'(?:\s+(?:buy\s+)?\S+(?:\s+\S+){0,4})?$','sell':r'\s+(?:all|\S+)$','buy':r'\s+\S+(?:\s+\S+){0,4}$','energy':r'$','cooldown':r'$','hunt':r'(?:\s+\S+)?$','crew':r'(?:\s+\S+(?:\s+\S+)?)?$','lottery':r'$','hangman':r'(?:\s+\S+)?$'}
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
        if not owner:return '', 'Transfers and gifts (?give, ?zelle, ?gift) are blocked unless the owner asks in this message.'
        if not args:return '', 'Usage: ?give <user> <amount|item>.'
        return '?'+word+(' '+args if args else ''), ''
    if pat is None and name in _learned():pat=r'$'
    if pat is None:return '', f'`?{word}` is not an allowed Havoc command. Allowed on your own account: fish, mine, hunt, daily, shop, sell, buy, energy, cooldown, wheel (free or paid), bet, money/balance/stats, help, charm, value, top, gdp, crew, and the free fun commands. Transfers and gifts need the owner.'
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
_HINT=re.compile(r'(?i)\b(?:use|check|try|run|see|type|do)\s+`?(\?[a-z]+(?:\s+(?:free|paid|buy|all|record|[a-z0-9-]+))?)`?|\b(\?[a-z]+)(?:\s+\((?:free)[^)]*\))?')
_BAD=re.compile(r'(?i)\b(?:invalid|unknown command|already (?:bought|claimed|done|used|spun)|daily already)\b')
_GIST=re.compile(r'(?i)\b(won|got|caught|mined|landed on|earned|lost|received|found|have|has)\b\s*([^.!\n]{1,97})')
_SELF=re.compile(r'(?im)^\s*(?:\[\d+\]\s*)?(?:[\w.-]+:\s*)?`?(\?[a-z]+(?:\s+[a-z0-9@]+){0,2})`?\s*$')
_DENY=re.compile(r"(?i)\b(?:i )?(?:do not|don't|dont) have (?:a |an |my own )?(?:user )?account\b|\bi can(?:no|')t (?:play|run|use) (?:havoc|it|that|commands)")
MAX_CMDS=30
MAX_S=600
GAP=2.0
_LAST=[0.0]
_GOAL_N=re.compile(r'(?i)(?:earn|make|reach|until(?:\s+you\s+reach)?|get to)\s+\$?\s*(\d[\d,]{2,})')
_BAL=re.compile(r'(?i)(?:balance|wallet|money|now have|you (?:now )?have|has)\s*[:\s]*\$?\s*(\d[\d,]{2,})|\$\s*(\d[\d,]{2,})')
_ENERGY=re.compile(r"(?i)\b(?:no energy|out of energy|not enough energy|energy is (?:empty|0|zero)|need more energy)\b")
_CD=re.compile(r'(?i)\b(?:on cooldown|\bcooldown\b|wait (?:another )?(?:a (?:few|couple) minutes?|\d+\s*min))')
_SLOW=re.compile(r'(?i)(?:slow down[:!.]?\s*)?(?:try \S+ again in|try again in|again in)\s+(\d+)\s*(s(?:ec(?:ond)?s?)?|m(?:in(?:ute)?s?)?)?')
_STOP=re.compile(r'(?i)^\s*(?:@?(?:ami|adam)\b[,:]?\s*)?(?:stop|halt|cancel|quit)(?:\s+(?:that|it|playing|havoc))?\s*[.!?]?\s*$')
_ACT=re.compile(r"(?i)i can(?:no|'?)t play (?:the )?(?:havoc )?bot for you|i(?:'m| am) not allowed to act as another user")
def goal_amount(text:str):
    m=_GOAL_N.search(text or '')
    return int(m.group(1).replace(',','')) if m else None
def is_goal(text:str)->bool:
    return goal_amount(text) is not None or bool(re.search(r'(?i)\b(?:keep (?:playing|going)|continue playing|grind)\b',text or ''))
def parse_balance(text:str):
    m=_BAL.search(text or '')
    if not m:return None
    g=next((x for x in m.groups() if x),None)
    return int(g.replace(',','')) if g else None
_SHOP_ROW=re.compile(r'(?i)(?:^|[\s:])(?:#|\[)?(\d+)(?:[.:)\]]|\b)\s+([A-Za-z][A-Za-z0-9][A-Za-z0-9 \'-]{0,40})')
def shop_buy(text:str,want:str='fishing pole')->str:
    want=re.sub(r'\s+',' ',want or 'fishing pole').strip().lower()
    for m in _SHOP_ROW.finditer(text or ''):
        n,raw=m.group(1),re.sub(r'\s+',' ',m.group(2)).strip()
        name=re.split(r'\s+[—\-|]\s+|\s{2,}',raw)[0].strip()
        nlow=name.lower()
        if want in nlow or nlow in want or want.replace('pole','rod') in nlow or want.replace('rod','pole') in nlow:return f'?shop buy {n}'
    return ''
def slow_wait(text:str):
    m=_SLOW.search(text or '')
    if not m:return None
    n=int(m.group(1));u=(m.group(2) or 's').lower()
    return None if u.startswith('m') else n+1
def hints(text:str)->list:
    out=[]
    for m in _HINT.finditer(text or ''):
        g=next((x for x in m.groups() if x), '')
        if g:
            c=g if str(g).startswith('?') else '?'+g
            if c not in out:out.append(c)
    t=str(text or '')
    if re.search(r'(?i)need a (?:fishing )?(?:pole|rod)|check \?shop',t) and '?shop' not in out:out.append('?shop')
    buy=shop_buy(t)
    if buy and buy not in out and not re.search(r'(?i)\bbought\b',t):out.append(buy)
    return out
def owner_stop(h,ch)->bool:
    try:ctx=h.read(ch,17) if h is not None and hasattr(h,'read') else []
    except Exception:ctx=[]
    for x in reversed(ctx or []):
        uid=str(x.get('user_id') or x.get('uid') or '')
        user=str(x.get('user') or x.get('username') or '')
        if (uid==str(OWNER_ID) or user.lower()=='amnibro') and _STOP.search(str(x.get('text') or x.get('content') or '')):return True
    return False
def _blocked(text:str)->str:
    if _ENERGY.search(text or ''):return 'energy'
    if _CD.search(text or ''):return 'cooldown'
    return ''
def next_cmd(reply:str,last:str,ran:list,goal,bal)->str:
    block=_blocked(reply)
    if block:return ''
    for h in hints(reply):
        cmd,err=resolve(h,is_owner())
        if not err and cmd and ran.count(cmd)<7:return cmd
    if last=='?shop':
        buy=shop_buy(reply or '')
        if buy:
            cmd,err=resolve(buy,is_owner())
            if not err:return cmd
    if last.startswith('?shop buy') or (re.search(r'(?i)\bbought\b',reply or '') and re.search(r'(?i)pole|rod',(reply or '')+last)):
        cmd,err=resolve('?fish',is_owner())
        if not err:return cmd
    if last in ('?fish','?mine','?hunt') and re.search(r'(?i)(?:caught|mined|backpack|inventory|went into)',reply or ''):
        cmd,err=resolve('?sell all',is_owner())
        if not err and ran.count('?sell all')<7:return cmd
    if '?daily' not in ran:
        cmd,err=resolve('?daily',is_owner())
        if not err:return cmd
    cmd,err=resolve('?fish' if last!='?fish' or '?fish' not in ran[-1:] else ('?mine' if last=='?fish' else '?fish'),is_owner())
    if err:return ''
    if ran.count(cmd)>=7:return ''
    return cmd
def _progress(goal,bal,blocked,ran)->str:
    cmds=', '.join(f'`{c}`' for c in ran) or 'no commands'
    if blocked=='stopped by owner':core='Stopped at the owner\'s request.'
    elif blocked=='energy':core='Stopped: energy is empty.'
    elif blocked=='cooldown':core='Stopped: a command is on cooldown.'
    elif goal is not None and bal is not None and bal>=goal:core=f'Reached ${bal} (goal ${goal}).'
    elif bal is not None and goal is not None:core=f'Balance ${bal} of ${goal}.'
    elif bal is not None:core=f'Balance ${bal}.'
    else:core='Played on my own Havoc account.'
    nxt='wait, then try again' if blocked in ('energy','cooldown') else ('done' if (goal is not None and bal is not None and bal>=goal) else (f'`{ran[-1]}`' if ran else '?fish'))
    if blocked in ('energy','cooldown'):nxt='wait for '+blocked+', then `?fish`'
    elif goal is not None and bal is not None and bal>=goal:nxt='done'
    elif ran:nxt='`?fish`'
    return f'{core} Ran {len(ran)} command'+('s' if len(ran)!=1 else '')+f' ({cmds}). Next: {nxt}.'
def goal_play(channel:str='',start:str='')->str:
    ch=str(channel or getattr(CTX,'channel','') or '')
    if not ch:return 'play_havoc needs a channel.'
    h=getattr(CTX,'haven',None)
    if h is None:
        from amni.serve import haven_ami as ha;h=ha.client()
    msg=str(getattr(CTX,'msg','') or '')
    if not asked(msg):return 'play_havoc only runs when the CURRENT message asks to play. Do not copy another bot or invent commands such as hc file.js. Tell the user to ask you to play.'
    goal=goal_amount(msg);t0=time.time();ran=[];bal=None;blocked='';cmd=start or pick(msg)
    if not getattr(CTX,'outs',None):CTX.outs=[]
    while len(ran)<MAX_CMDS and time.time()-t0<MAX_S:
        if owner_stop(h,ch):blocked='stopped by owner';break
        c,err=resolve(cmd,is_owner())
        if err:blocked=err;break
        failed=(getattr(CTX,'failed',None) or {}).get(c)
        if failed and re.search(r'(?i)invalid|unknown command',failed or ''):
            nxt=next_cmd(failed,c,ran,goal,bal)
            if not nxt or nxt==c:blocked=failed;break
            cmd=nxt;continue
        text=_send(h,ch,c);n=0
        while slow_wait(text) and n<7:
            time.sleep(slow_wait(text));text=_send(h,ch,c);n+=1
        ran.append(c)
        got=parse_balance(text);bal=got if got is not None else bal
        if re.search(r'(?i)\bbought\b',text or '') and c.startswith('?shop buy') and (getattr(CTX,'failed',None) or {}).get('?fish'):
            try:del CTX.failed['?fish']
            except Exception:pass
        if goal is not None and bal is not None and bal>=goal:break
        blocked=_blocked(text)
        if blocked:break
        nxt=next_cmd(text or '',c,ran,goal,bal)
        if not nxt:break
        cmd=nxt
    CTX.outs=getattr(CTX,'outs',[]) or []
    return _progress(goal,bal,blocked,ran)
def _send(h,ch,cmd)->str:
    gap=max(0.0,float(GAP)- (time.time()-_LAST[0]))
    if gap and _LAST[0]:time.sleep(gap)
    _LAST[0]=time.time()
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
    given=str(command or '').strip()
    if is_goal(msg):return goal_play(ch,given)
    want=pick(msg) if (not given) and not getattr(CTX,'outs',None) and re.search(r'(?i)\b(?:free|paid|buy|bet|mine|daily|balance|money|stats|how much|fish)\b',msg) else ''
    cmd,err=resolve(given or want or pick(msg),is_owner())
    if err:return err
    if cmd=='?wheel paid' and not re.search(r'(?i)\b(?:paid|buy)\b',msg):cmd='?wheel free'
    if cmd in {o.get('cmd') for o in (getattr(CTX,'outs',None) or [])}:
        prev=next((o.get('text') or '' for o in CTX.outs if o.get('cmd')==cmd),'')
        return f'You already ran `{cmd}` and it did not work (Havoc: {prev[:177]}). Do not repeat it; pick a different command or stop.' if (getattr(CTX,'failed',None) or {}).get(cmd) else f'You already ran `{cmd}`. Do not repeat it; pick a different command or stop.'
    bad=(getattr(CTX,'failed',None) or {}).get(cmd)
    if bad:return f'You already ran `{cmd}` and it did not work (Havoc: {bad[:177]}). Do not repeat it; pick a different command or stop.'
    h=getattr(CTX,'haven',None)
    if h is None:
        from amni.serve import haven_ami as ha;h=ha.client()
    t=_send(h,ch,cmd);ran=[cmd]
    for _ in range(2):
        hs=hints(t or '');nxt,e=resolve(hs[0],is_owner()) if hs else ('','x')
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
    if is_goal(content):
        if not outs:
            o=goal_play(channel);tr=list(tr or [])+[{'tool':'play_havoc','args':{'command':'goal'},'chars':len(o)}]
            return o,tr
        return _progress(goal_amount(content),None,'', [o['cmd'] for o in outs]),tr
    m=_SELF.search(a or '')
    if not outs:
        o=play(m.group(1) if m else '',channel);tr=list(tr or [])+[{'tool':'play_havoc','args':{'command':m.group(1) if m else ''},'chars':len(o)}]
        return (summary(outs) if outs else o),tr
    if _ACT.search(a or '') or _DENY.search(a or ''):
        return (summary(outs) or 'I play Havoc on my own account; I am not acting as another user.'),tr
    return (summary(outs) if (_copies(a,outs) or _SELF.search(a or '') or _DENY.search(a or '')) else a),tr
