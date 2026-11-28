import os,re,threading,time
from collections import Counter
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
_GAMEW=re.compile(r'(?i)\bhavoc\b|\bgame\b|\bwheel\b|\bspin\b|\bfish(?:ing)?\b|\bmine\b|\bmining\b|\bdaily\b|\bbet\b|\bshop\b|\bsell\b|\bbalance\b|\bwallet\b|\bcoins?\b|\bplay(?:ing)?\b|\?[a-z]{2,17}\b')
_CHAT=re.compile(r"(?i)\b(?:ideas?|suggest(?:ions?)?|recommend(?:ations?)?|advice|tips?|thoughts?|opinion|what should i|what (?:would|do) you (?:like|want|think)|help me (?:pick|choose|plan|think|write)|for my (?:wife|husband|mom|dad|kids?|son|daughter|friend|family|girlfriend|boyfriend|partner)|christmas|birthday|gifts? for|present for)\b")
_XFER_ASK=re.compile(r'(?i)\?(?:give|zelle|gift)\b|\b(?:give|zelle|gift|send)\s+(?:@\S+|him|her|them|\w+)\s+(?:\$\s*)?\d[\d,]*|\b(?:give|zelle|gift|send)\s+(?:\$\s*)?\d[\d,]*\s*(?:\$|dollars|coins|cash)?\s+to\s+@?\S+')
_GAMEX=re.compile(r'(?i)\bhavoc\b|\bwheel\b|\bspin\b|\bfish(?:ing)?\b|\bmine\b|\bdaily\b|\bbet\b|\bshop\b|\bsell\b|\bcoins?\b|\?[a-z]{2,17}\b')
def chat_only(text:str)->bool:
    t=str(text or '')
    return bool(_CHAT.search(t)) and not _GAMEX.search(t)
def game_ask(text:str,owner=None)->bool:
    t=str(text or '').strip()
    return bool(_ASK.search(t) or ((owner if owner is not None else is_owner()) and _XFER_ASK.search(t)))
def asked(text:str,owner=None)->bool:
    from amni.serve import intent as _in
    return _in.classify(text,owner)=='game' if _in.stage('gate') else game_ask(text,owner)
def bind(h,ch,m,owner=False)->None:
    CTX.haven=h;CTX.channel=str(ch or '');CTX.msg=str((m or {}).get('content') or '');CTX.user_id=(m or {}).get('user_id');CTX.mid=(m or {}).get('id');CTX.abstained=False;CTX.owner=bool(owner);CTX.outs=[];CTX.failed={}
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
def _txt(m)->str:return re.sub(r'[ \t]*\n[\s]*','\n',re.sub(r'[ \t]+',' ',str((m or {}).get('content') or (m or {}).get('text') or ''))).strip()
_HINT=re.compile(r'(?i)\b(?:use|check|try|run|see|type|do)\s+`?(\?[a-z]+(?:\s+(?:free|paid|buy|all|record|[a-z0-9-]+))?)`?|\b(\?[a-z]+)(?:\s+\((?:free)[^)]*\))?')
_BAD=re.compile(r'(?i)\b(?:invalid|unknown command|already (?:bought|claimed|done|used|spun)|daily already)\b')
_GIST=re.compile(r'(?i)\b(won|got|caught|mined|landed on|earned|lost|received|found|have|has)\b\s*([^.!\n]{1,97})')
_SELF=re.compile(r'(?im)^\s*(?:\[\d+\]\s*)?(?:[\w.-]+:\s*)?`?(\?[a-z]+(?:\s+[a-z0-9@]+){0,2})`?\s*$')
_DENY=re.compile(r"(?i)\b(?:i )?(?:do not|don't|dont) have (?:a |an |my own )?(?:user )?account\b|\bi can(?:no|')t (?:play|run|use) (?:havoc|it|that|commands)")
GAP=2.0
GAME={'name':'havoc','prefix':'?','help':['?help'],'user':'havoc'}
_LAST=[0.0]
_GOAL_N=re.compile(r'(?i)(?:earn|make|reach|until(?:\s+you\s+reach)?|get to)\s+\$?\s*(\d[\d,]{2,})')
_STOP=re.compile(r'(?i)^\s*(?:@?(?:ami|adam)\b[,:]?\s*)?(?:stop|halt|cancel|quit)(?:\s+(?:that|it|playing|havoc))?\s*[.!?]?\s*$')
_ACT=re.compile(r"(?i)i can(?:no|'?)t play (?:the )?(?:havoc )?bot for you|i(?:'m| am) not allowed to act as another user")
def goal_amount(text:str):
    m=_GOAL_N.search(text or '')
    return int(m.group(1).replace(',','')) if m else None
def is_goal(text:str)->bool:
    return goal_amount(text) is not None or bool(re.search(r'(?i)\b(?:keep (?:playing|going)|continue playing|grind)\b',text or ''))
def hints(text:str)->list:
    out=[]
    for m in _HINT.finditer(text or ''):
        g=next((x for x in m.groups() if x), '')
        if g:
            c=g if str(g).startswith('?') else '?'+g
            if c not in out:out.append(c)
    return out
def owner_stop(h,ch)->bool:
    try:ctx=h.read(ch,17) if h is not None and hasattr(h,'read') else []
    except Exception:ctx=[]
    for x in reversed(ctx or []):
        uid=str(x.get('user_id') or x.get('uid') or '')
        user=str(x.get('user') or x.get('username') or '')
        if (uid==str(OWNER_ID) or user.lower()=='amnibro') and _STOP.search(str(x.get('text') or x.get('content') or '')):return True
    return False
def _progress(goal,bal,end,ran,facts=())->str:
    won=goal is not None and bal is not None and bal>=goal
    core="Stopped at the owner's request." if end=='stopped by owner' else 'Stopped: energy is empty.' if end=='energy is empty' else f'Reached ${bal} (goal ${goal}).' if won else f'Balance ${bal} of ${goal}.' if bal is not None and goal is not None else f'Balance ${bal}.' if bal is not None else 'Played on my own Havoc account.'
    cmds=', '.join(f'`{c}`'+(f' x{k}' if k>1 else '') for c,k in Counter(ran).items()) or 'no commands'
    why=f' Stopped at the {end}.' if 'cap' in str(end or '') and not won else ' Too many commands failed.' if end=='too many invalid commands' else ''
    nxt='done' if won else 'wait for energy, then ask me again' if end=='energy is empty' else 'ask me to keep going'
    return f'{core} Ran {len(ran)} command'+('s' if len(ran)!=1 else '')+f' ({cmds}).{why}'+(f' Learned {len(facts)} thing'+('s' if len(facts)!=1 else '')+' for next time.' if facts else '')+f' Next: {nxt}.'
def game()->dict:return {**GAME,'guard':resolve}
def goal_play(channel:str='',start:str='')->str:
    ch=str(channel or getattr(CTX,'channel','') or '')
    if not ch:return 'play_havoc needs a channel.'
    h=getattr(CTX,'haven',None)
    if h is None:
        from amni.serve import haven_ami as ha;h=ha.client()
    msg=str(getattr(CTX,'msg','') or '')
    if not asked(msg):return 'play_havoc only runs when the CURRENT message asks to play. Do not copy another bot or invent commands such as hc file.js. Tell the user to ask you to play.'
    from amni.serve import agent_loop as _lp,reason_loop as _rl
    if not getattr(CTX,'outs',None):CTX.outs=[]
    from amni.serve import intent as _in
    from amni.serve import havoc_agent as _hx
    prev=(_hx.state().get(ch) or {}).get('summary','');goal=goal_amount(msg);r=_rl.run(_rl.squeeze(msg,277)+(f' Start with: {start}.' if start else '')+(f' Last time: {_rl.squeeze(prev,277)}' if prev else ''),game(),lambda c:_send(h,ch,c),getattr(CTX,'chat',None) or _lp.llama(),_bot(),ch,goal,is_owner(),lambda:owner_stop(h,ch),_in.stage('think'),str(getattr(CTX,'mid',None) or int(time.time())))
    CTX.reason=r;from amni.serve import haven_policy as _po
    out=_po.drop_verdict(_rl.private(_progress(goal,r['balance'],r['end'],r['cmds'],r['facts'])));d=_hx.state();d.setdefault(ch,{'cooldowns':{},'last':[]})['summary']=_rl.squeeze(out+' Plan was: '+next((x['plan'] for x in reversed(r['trace']) if x.get('plan')),''),377);_hx._put(d)
    return out
def _send(h,ch,cmd,user:str='havoc')->str:
    gap=max(0.0,float(GAP)- (time.time()-_LAST[0]))
    if gap and _LAST[0]:time.sleep(gap)
    _LAST[0]=time.time()
    try:
        code=str((h.channel(ch) or {}).get('code') or ch)
        with h.cv:h.box.pop('from:'+code+':'+user,None)
    except Exception:pass
    r=h.post(ch,cmd);mid=(r or {}).get('message_id') if isinstance(r,dict) else None
    wait=getattr(h,'wait_from',None)
    t=_txt(wait(ch,user,reply_to=mid,t=WAIT_S) if callable(wait) else None)
    getattr(CTX,'outs',[]).append({'cmd':cmd,'text':t})
    if not t or _BAD.search(t):CTX.failed=getattr(CTX,'failed',{});CTX.failed[cmd]=t or 'no reply'
    return t
def play(command:str='',channel:str='')->str:
    msg=str(getattr(CTX,'msg','') or '')
    if not asked(msg):return 'play_havoc only runs when the CURRENT message asks to play. Do not copy another bot or invent commands such as hc file.js. Tell the user to ask you to play.'
    ch=str(channel or getattr(CTX,'channel','') or '')
    if not ch:return 'play_havoc needs a channel.'
    given=str(command or '').strip()
    if not given and not _GAMEW.search(msg):return 'No game command was asked for in this message. Do not play Havoc; answer the person in text.'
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
        if e or nxt in ran or nxt in (getattr(CTX,'failed',None) or {}) or nxt.split(' ')[0]!=cmd.split(' ')[0]:break
        t=_send(h,ch,nxt);ran.append(nxt)
    if len(ran)==1:return f'Posted `{cmd}`, but Havoc did not reply within {WAIT_S}s.' if not t else f'Havoc: {t[:277]}'
    return f"Ran `{ran[0]}`; Havoc pointed to `{ran[1]}`"+(f", then `{ran[2]}`" if len(ran)>2 else '')+f", so I ran it. Havoc: {(t or 'no reply')[:277]}"
def _gist(t:str)->str:
    m=_GIST.search(t or '')
    return (m.group(1).lower()+' '+m.group(2).strip()) if m else ''
def summary(outs:list)->str:
    if not outs:return ''
    from amni.serve import reason_loop as _rl
    cmds=' then '.join(f"`{o['cmd']}`" for o in outs);g=_gist(outs[-1].get('text') or '');o=_rl.outcome(outs[-1].get('text') or '')
    if o in ('fail','invalid','energy','wait'):return f"I tried {cmds}, but it didn't work: {_rl.squeeze(outs[-1]['text'],117).rstrip('.')}."
    return f'I ran {cmds}.'+(f' Result: {g}.' if g else (' Havoc did not reply.' if not outs[-1].get('text') else " Havoc's reply is just above."))
def _copies(a:str,outs:list)->bool:
    w=lambda x:re.findall(r"[a-z0-9']+",str(x or '').lower());g=lambda x:set(zip(*[x[i:] for i in range(4)]))
    aw=w(a);ga=g(aw)
    return bool(_HINT.search(a or '') and outs) or any(o.get('text') and (w(o['text'])==aw or (len(ga)>0 and len(ga-g(w(o['text'])))<=1 and len(ga&g(w(o['text'])))>=0.6*max(1,len(g(w(o['text'])))))) for o in outs)
def ensure(a:str,tr:list,content:str,channel:str='')->tuple:
    a,tr=_ensure(a,tr,content,channel)
    from amni.serve import haven_policy as _po,intent as _in,reason_loop as _rl
    if getattr(CTX,'outs',None) is not None and asked(content):return _po.drop_verdict(_rl.private(a)),tr
    return (_in.check(a,content,_bot().title()) if _in.stage('check') and os.environ.get('AMNI_GGUF_URL') and not any((x.get('tool') if isinstance(x,dict) else '') not in ('play_havoc','haven_read','havoc_help') for x in (tr or [])) else a),tr
def _ensure(a:str,tr:list,content:str,channel:str='')->tuple:
    outs=getattr(CTX,'outs',None)
    if outs is None or not asked(content) or getattr(CTX,'abstained',False):return a,tr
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
