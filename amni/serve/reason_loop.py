import json,os,re,select,shutil,subprocess,time,zlib
from pathlib import Path
from amni.serve import agent_learn as _al,agentic as _ag
DEPTH=3;STEPS=37;SUB_STEPS=7;MAX_CMDS=30;MAX_S=600;TTL=1777;WAIT_MAX=17
_XFER=re.compile(r'(?i)\b(?:give|gift|zelle|pay|send|transfer|donate|trade|wire|tip)\b')
_WAIT=re.compile(r'(?i)(?:again|retry|wait|cooling)\D{0,17}?\bin\s+(\d+)\s*(s(?:ec(?:ond)?s?)?|m(?:in(?:ute)?s?)?|h(?:ours?|rs?)?)?\b')
_ENERGY=re.compile(r"(?i)\b(?:no energy|out of energy|not enough energy|energy is (?:empty|0|zero)|need more energy)\b")
_INVALID=re.compile(r"(?i)\b(?:unknown (?:command|order|code|item)|invalid|not a valid|no (?:item|command) called|there'?s no (?:item|command)|doesn'?t exist|usage:|unrecognized)")
_FAIL=re.compile(r"(?i)\b(?:can(?:no|')t afford|insufficient|not enough (?:money|cash|coins|credits)|you need an? |needs? an? \w+ (?:first|from)|bare hands|with your hands|no \w+ equipped|already (?:claimed|bought|used|collected))")
_MONEY=re.compile(r'(?i)(?:now have|balance(?: is)?|wallet|you have|credits?:|has(?= \$))\s*:?\s*\$?\s*(\d[\d,]*(?:\.\d+)?)(?!\s*(?:energy|casts?|items?)\b)')
_CHANGE=re.compile(r'(?i)\b(?:bought|acquired|purchased|equipped|received|claimed|caught|mined|sold|salvaged|earned|won)\b')
_PRIV=re.compile(r'(?is)<think>.*?</think>|<\|?(?:scratch|reason)[^>]*>.*?</(?:scratch|reason)[^>]*>|^\s*(?:scratchpad|think(?:ing)?|thought|hypothesis|observation|reflect(?:ion)?|private (?:notes?|reasoning))\s*:[^\n]*\n?',re.M)
def private(t:str)->str:return re.sub(r'[ \t]{2,}',' ',_PRIV.sub('',_PRIV.sub('',str(t or '')))).strip()
def squeeze(t:str,n:int=377)->str:
    t=re.sub(r'c#[0-9a-fA-F]{6}|#c\b|<t:\d+(?::\w)?>|[*_`~]','',str(t or '')).replace('·','|')
    return re.sub(r'\s+',' ',re.sub(r'[^\x20-\x7e\n]+',' ',t)).strip()[:n]
def money(t:str):
    m=[x for x in _MONEY.finditer(t or '')]
    if not m:return None
    g=next(x for x in m[-1].groups() if x);return int(float(g.replace(',','')))
def wait_s(t:str):
    m=_WAIT.search(t or '')
    return None if not m else int(m.group(1))*{'s':1,'m':60,'h':3600}[(m.group(2) or 's')[0].lower()]
def outcome(t:str)->str:
    s=str(t or '')
    return 'no reply' if not s.strip() else 'energy' if _ENERGY.search(s) else 'ok' if s.count('\n')>=3 else 'wait' if wait_s(s) is not None and re.search(r'(?i)again|retry|slow|cool|wait',s) else 'invalid' if _INVALID.search(s) else 'fail' if _FAIL.search(s) else 'ok'
def verb(cmd:str,prefix:str='?')->str:return (str(cmd or '').strip()[len(prefix):].split(' ') or [''])[0].lower()
def guard(cmd:str,prefix:str,owner:bool=False):
    c=re.sub(r'\s+',' ',str(cmd or '').strip().strip('`').splitlines()[0] if str(cmd or '').strip() else '')
    c=c if c.startswith(prefix) else prefix+c
    return ('','Transfers and gifts are blocked unless the owner asks.') if _XFER.search(c) and not owner else ('','Name one command.') if len(c)<=len(prefix) else ('',f'Commands are one short line ({len(c)} chars).') if len(c)>57 else (c,'')
class Atex:
    def __init__(s,d):s.d=Path(d);s.d.mkdir(parents=True,exist_ok=True);s.p=None;s.i=1
    def _rpc(s,m,w=True,t=7.0):
        s.p.stdin.write(json.dumps(m)+'\n');s.p.stdin.flush()
        return json.loads(s.p.stdout.readline() or '{}') if w and select.select([s.p.stdout],[],[],t)[0] else {}
    def call(s,name:str,args:dict)->str:
        try:
            if s.p is None or s.p.poll() is not None:
                s.p=subprocess.Popen([os.environ.get('AMI_ATEX_BIN') or shutil.which('atex') or os.path.expanduser('~/.local/bin/atex'),'serve','--atex-dir',str(s.d)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,env={**os.environ,'ATEX_NO_UPDATE':'1'})
                s._rpc({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'reason','version':'1'}}});s._rpc({'jsonrpc':'2.0','method':'notifications/initialized'},False)
            s.i+=1;return ''.join(c.get('text','') for c in (s._rpc({'jsonrpc':'2.0','id':s.i,'method':'tools/call','params':{'name':name,'arguments':args}}).get('result') or {}).get('content') or [])
        except Exception:return ''
    def close(s):
        if s.p is not None:
            try:
                for x in (s.p.stdin,s.p.stdout):
                    if x:x.close()
                s.p.kill();s.p.wait(3)
            except Exception:pass
        s.p=None
def hits(raw:str,keep=lambda ln:True)->list:return [ln.strip() for ln in str(raw or '').splitlines() if ln.strip() and not ln.startswith(('--- ','also:','No ','no ')) and keep(ln)]
def keyed(raw:str)->list:return [(m.group(1),x.strip()) for m,x in ((re.match(r'--- (?:manual::)?(\S+)',b.splitlines()[0]),'\n'.join(x for x in b.splitlines()[1:] if 'also:' not in x and 'manual::' not in x)) for b in re.split(r'(?m)^(?=--- )',str(raw or '')) if b.startswith('--- ')) if m and x.strip()]
def pad_root(bot:str='')->Path:return Path(os.path.expanduser(os.environ.get('AMI_SCRATCH_DIR') or '~/.local/share/ami-atex/scratch'))/(bot or os.environ.get('AMI_NAME') or 'ami').lower()
def sweep(bot:str='',now:float=0.0)->int:
    r=pad_root(bot);old=[p for p in (r.iterdir() if r.is_dir() else []) if p.is_dir() and (now or time.time())-p.stat().st_mtime>TTL]
    for p in old:shutil.rmtree(p,ignore_errors=True)
    return len(old)
class Pad:
    def __init__(s,bot:str,channel:str,task:str):
        sweep(bot);s.dir=pad_root(bot)/re.sub(r'[^a-z0-9-]+','-',f'{channel}-{task}'.lower())[:77];shutil.rmtree(s.dir,ignore_errors=True);s.kb=Atex(s.dir);s.n=0;s.log=[]
    def put(s,kind:str,text:str)->None:
        for ln in [x for x in str(text or '').splitlines() if x.strip()][:37] if kind=='help' else [text]:
            s.n+=1;t=squeeze(ln,377);s.log.append((kind,t));s.kb.call('atex_remember',{'key':f'{kind}/{s.n:03d}','text':t})
    def recall(s,query:str,k:int=7)->list:
        got=keyed(s.kb.call('atex_search',{'query':squeeze(query,200),'k':k+7,'max_chars':1777}))
        return [t for key,t in got if not key.startswith('help/')][:k]
    def ref(s,n:int=2777)->str:return '\n'.join(dict.fromkeys(t for k,t in s.log if k=='help'))[:n]
    def close(s):s.kb.close();shutil.rmtree(s.dir,ignore_errors=True)
def longterm(query:str,game:str,bot:str='',k:int=7)->list:
    kb=Atex(_al.root(bot)/'kb')
    try:got=hits(kb.call('atex_search',{'query':squeeze(game+' '+query,200),'k':k,'max_chars':777}),lambda ln:ln.lower().startswith(game.lower()+':'))
    finally:kb.close()
    return [re.sub(r'\s*\(tier.*$','',x) for x in got][:k] or [f"{key}: {f['value']}" for key,f in _al.lookup(query,bot,k,game.lower()+':')]
CONF_MIN=int(os.environ.get('AMI_CONF_MIN') or 4)
_S=lambda n:{'type':'string','maxLength':n}
_C={'type':'integer','minimum':0,'maximum':9}
FRAME={'type':'object','properties':{'reading':_S(117),'goal_conf':_C,'progress':_S(177),'dead_ends':_S(177),'open':_S(117),'question':_S(177)},'required':['reading','goal_conf','progress','dead_ends','open','question']}
SCHEMA={'type':'object','properties':{'happened':_S(117),'cause':{'enum':['skill','luck','rule','none']},'belief':_S(117),'criteria':_S(177),'goal_conf':_C,'align':_S(117),'move_conf':_C,'kind':{'enum':['act','subgoal','done','give_up']},'command':_S(57),'subgoal':_S(117)},'required':['happened','cause','belief','criteria','goal_conf','align','move_conf','kind','command','subgoal']}
def system(bot:str,game:dict)->str:
    return (f"You are {bot}, playing the chat game {game['name']} on your own account by posting commands. Everything you write here is private and never posted; only the command is sent. "
        "You steer by your own CRITERIA: what progress looks like, what a dead end looks like, and what is still unknown. You wrote them from what you perceived; rewrite them whenever a result shows that what counts as aligned with the goal has changed. "
        "Each turn reply with one JSON object: happened (what the LAST result showed), cause (skill if your choice produced it, luck if chance did, rule if it revealed how the game works, none), belief (one reusable thing you now believe, or empty), criteria (your rewritten criteria if they changed, else empty), goal_conf (0-9, how sure you still are what the USER wants, not how the game works), align (one line: how the next move serves the goal by your criteria), move_conf (0-9, how sure that move helps), kind (act, subgoal, done, or give_up), command (one exact command when kind is act, else empty), subgoal (a smaller prerequisite goal when kind is subgoal, else empty). "
        f"Rules: commands start with {game['prefix']}. Use only syntax you have seen in game output or LEARNED notes; never guess a form. When unsure of syntax, read help first ({', '.join(game['help'])}) and fill its placeholders with real values from the output. Never repeat an invalid command. Transfers or gifts to other players are not allowed. Cooldown or slow-down messages only mean wait; the program waits for you. The goal is settled; find out how the game works by playing. Use done when the goal is met, give_up if it cannot be done.")
def decide(chat,sysm:str,user:str,sch=SCHEMA,ask:str='Next JSON step.')->dict:
    st=_ag._parse_step(chat([{'role':'system','content':sysm},{'role':'user','content':user+'\n\n'+ask}],sch,277,False,0.2));return st if isinstance(st,dict) else {}
def conf(v)->int:
    try:return max(0,min(9,int(v)))
    except Exception:return 9
def slug(t:str)->str:return '-'.join([w for w in re.findall(r'[a-z]{3,}',re.sub(r'@\S+','',str(t or '').lower()))][:5])[:57] or 'goal'
def run(goal:str,game:dict,act,chat,bot:str='',channel:str='',target=None,owner:bool=False,stop=lambda:False,task:str='',uid:str='')->dict:
    from amni.serve import ptex as _px
    tid=task or str(int(time.time()));g0=game['name'].lower();pad=Pad(bot,channel,tid);S={'waits':[],'lessons':[],'failed':{},'ref':set(),'cmds':[],'steps':0,'t0':time.time(),'bal':None,'invalid':set(),'outs':[],'stop':'','beliefs':[],'trace':[],'helped':False,'target':target,'crit':[],'question':'','reading':'','rejs':{}}
    sysm=system(bot or 'the player',game);known=longterm(goal+' '+' '.join(game['help']),game['name'],bot)
    S['helped']=bool(known);lk='\n'.join('- '+x for x in known[:7])
    rec=lambda **k:_px.write(bot,{'type':'step','task':f'{g0}-{tid}','game':g0,'uid':str(uid or ''),'step':S['steps'],'goal':squeeze(goal,277),'criteria':S['crit'][-1][1] if S['crit'] else '',**k})
    def over()->str:return S['stop'] or ('goal reached' if S['target'] is not None and S['bal'] is not None and S['bal']>=S['target'] else f'{MAX_CMDS} command cap' if len(S['cmds'])>=MAX_CMDS else 'step cap' if S['steps']>=STEPS else 'time cap' if time.time()-S['t0']>=MAX_S else '')
    def send(c:str)->str:
        t=act(c);S['cmds'].append(c);n=0
        while outcome(t)=='wait' and (wait_s(t) or 0)<=WAIT_MAX and n<7 and not over():
            pad.put('wait',f'{c} -> {squeeze(t,177)} (waited {wait_s(t)+1}s, retried)');S['waits'].append((c,t));time.sleep(wait_s(t)+1);t=act(c);S['cmds'].append(c);n+=1
        return t
    try:fr=decide(chat,sysm,f"GOAL: {goal}"+(f"\nLEARNED (long-term):\n{lk}" if lk else '')+(f"\nTARGET: {target}" if target is not None else ''),FRAME,'Before playing, turn the goal into your own success criteria from what you know so far. JSON: reading (the goal in your own words), goal_conf (0-9: 9 = the goal names a concrete outcome you can check, 0 = it could mean unrelated things), progress (observable signals you are getting closer), dead_ends (signals a line of play is not working), open (what you must still find out), question (if goal_conf is below 5, one short question offering two concrete readings, else empty).')
    except Exception as e:fr={};S['stop']=f'model error {type(e).__name__}'
    S['reading']=squeeze(fr.get('reading'),177);crit=squeeze(f"progress: {fr.get('progress') or '?'} | dead ends: {fr.get('dead_ends') or '?'} | open: {fr.get('open') or '?'}",377);S['crit'].append((0,crit));pad.put('criteria',f'v1: {crit}');pad.put('reading',S['reading'])
    gc0=conf(fr.get('goal_conf'));rec(kind='frame',reading=S['reading'],goal_conf=gc0,question=squeeze(fr.get('question'),177))
    if gc0<CONF_MIN and not S['stop']:S['question']=squeeze(fr.get('question'),177) or f"Do you mean {S['reading'] or squeeze(goal,77)}, or something else?";S['stop']='clarify';pad.put('ask',f"goal_conf {gc0}: {S['question']}")
    def loop(g:str,depth:int,parent:str='')->str:
        last=None;n0=S['steps']
        while not over():
            if depth and S['steps']-n0>=SUB_STEPS:return 'subgoal step budget used'
            S['steps']+=1;q=' '.join(x for x in [g,(last or {}).get('cmd',''),squeeze((last or {}).get('text',''),177),(last or {}).get('align','')] if x)
            notes=[x for x in pad.recall(q) if x not in [y[1] for y in pad.log[-3:]]][:7];recent=[f'{k}: {v}' for k,v in pad.log[-3:] if k!='help'];ref=pad.ref();bl=[b['text'] for b in S['beliefs'][-5:]]
            alert='' if not last else f"\nALERT: `{last['cmd']}` was invalid. Find its exact syntax in REFERENCE or help before trying that action again." if last['out']=='invalid' else f"\nALERT: `{last['cmd']}` did not work ({last['out']}). Check it against your dead-end criteria and change approach." if last['out'] in ('fail','no reply') else ''
            alert+='' if S['helped'] else f"\nYou have not read this game's help yet. Run {game['help'][0]} first."
            user=(f"GOAL: {g}"+(f' (subgoal of: {parent}; depth {depth}/{DEPTH})' if depth else '')+f"\nYOUR READING: {S['reading']}\nCRITERIA (yours, revised {len(S['crit'])-1} times): {S['crit'][-1][1]}\nSTATE: balance {S['bal'] if S['bal'] is not None else 'unknown'}"+(f" of goal {S['target']}" if S['target'] is not None else '')+f"; commands {len(S['cmds'])}/{MAX_CMDS}; steps {S['steps']}/{STEPS}"
                +(f"\nBELIEFS:\n"+'\n'.join('- '+x for x in bl) if bl else '')+(f"\nREFERENCE (game output you already read; copy syntax from here):\n{ref}" if ref else '')+(f"\nLEARNED (long-term):\n{lk}" if lk else '')+(f"\nNOTES (scratchpad, retrieved):\n"+'\n'.join('- '+x for x in notes) if notes else '')+(f"\nRECENT:\n"+'\n'.join('- '+x for x in recent) if recent else '')
                +(f"\nLAST: `{last['cmd']}` -> {last['out']}: {squeeze(last['text'],777)}" if last else '')+(f"\nINVALID SO FAR (never repeat): {', '.join(sorted(S['invalid']))}" if S['invalid'] else '')+alert)
            try:st=decide(chat,sysm,user)
            except Exception as e:S['stop']=f'model error {type(e).__name__}';break
            kind=str(st.get('kind') or 'act');gc=conf(st.get('goal_conf'));mc=conf(st.get('move_conf'));al=squeeze(st.get('align'),177);bel=squeeze(st.get('belief'),177);cz=str(st.get('cause') or 'none');cr=re.sub(r'^(?:v\d+\s*(?:at step \d+)?\s*:\s*)+','',squeeze(st.get('criteria'),377),flags=re.I)
            if bel and last:S['beliefs'].append({'step':S['steps'],'text':bel,'cause':cz,'cmd':last['cmd'],'out':last['out']});pad.put('belief',f'{bel} ({cz})')
            if cr and cr!=S['crit'][-1][1]:S['crit'].append((S['steps'],cr));pad.put('criteria',f"v{len(S['crit'])} at step {S['steps']}: {cr}")
            if st.get('happened'):pad.put('happened',f"{squeeze(st['happened'],177)} ({cz})")
            if al:pad.put('align',f'{al} (goal {gc}/9, move {mc}/9)')
            S['trace'].append({'depth':depth,'happened':squeeze(st.get('happened'),177),'cause':cz,'belief':bel,'criteria':cr,'goal_conf':gc,'move_conf':mc,'align':al,'kind':kind,'command':str(st.get('command') or '')[:57],'subgoal':str(st.get('subgoal') or '')[:177]})
            base={'depth':depth,'happened':squeeze(st.get('happened'),177),'cause':cz,'belief':bel,'criteria_update':cr,'goal_conf':gc,'move_conf':mc,'align':al,'kind':kind}
            named=re.search(re.escape(game['prefix'])+r'[a-z][\w-]*',' '.join(str(st.get(k) or '') for k in ('align','subgoal')).lower())
            if kind in ('act','subgoal') and not str(st.get('subgoal') or '').strip() and not str(st.get('command') or '').strip() and (named or not S['helped']):kind='act';st['command']=named.group(0) if named else game['help'][0];base['kind']='act'
            if kind in ('done','give_up'):
                pad.put('outc',f"{kind} at depth {depth}: {al}");rec(**base,command='',outcome=kind,balance=S['bal'])
                S['dones']=S.get('dones',0)+1
                if depth or kind=='give_up' or S['target'] is None or S['dones']>=3:return kind
                last={'cmd':'(done)','out':'fail','text':f"Not done: balance {S['bal']} is below the goal {S['target']}.",'align':''};continue
            if kind=='subgoal' and str(st.get('subgoal') or '').strip().startswith(game['prefix']):kind='act';st['command']=st.get('command') or str(st['subgoal']).strip()
            if kind=='subgoal' and st.get('subgoal') and depth<DEPTH:
                rec(**base,command='',outcome='subgoal',balance=S['bal']);r=loop(squeeze(st['subgoal'],177),depth+1,g);pad.put('outc',f"subgoal '{squeeze(st['subgoal'],97)}' -> {r}");last={'cmd':'(subgoal)','out':'ok' if r=='done' else 'fail','text':f"Subgoal '{squeeze(st['subgoal'],97)}' ended: {r}.",'align':''}
                continue
            c,err=('',f'A subgoal needs text and depth under {DEPTH}; act directly.') if kind=='subgoal' else game['guard'](st.get('command') or '',owner)
            if not err and c in S['invalid']:err=f'`{c}` was already invalid; do not repeat it.'
            if not err and c in S['failed'] and not any(o['out']=='ok' and o['cmd']!=c and _CHANGE.search(o['text']) for o in S['outs'][S['failed'][c]:]):err=f'Not sent: `{c}` failed and nothing you own has changed since. Get what it needs first.'
            if not err and c in S['ref'] and not (last and last['out'] in ('invalid','no reply')):err=f'Not sent: the output of `{c}` is already under REFERENCE. Pick a game action from it.'
            if err:k=str(st.get('command') or '').strip()[:57];S['rejs'][k]=S['rejs'].get(k,0)+1;k and S['rejs'][k]>=2 and S['invalid'].add(k);pad.put('rej',f"{st.get('command') or kind}: {err}");rec(**base,command=str(st.get('command') or '')[:57],outcome='rejected',reply=err,balance=S['bal']);last={'cmd':str(st.get('command') or kind)[:57],'out':'rejected by the program, not sent','text':err,'align':al};continue
            if stop():S['stop']='stopped by owner';break
            pad.put('action',c);prev=[x['text'] for x in S['outs'] if x['cmd']==c];t=send(c);o=outcome(t);o='useless' if o=='ok' and t in prev and not _CHANGE.search(t) and t.count('\n')<3 else o;S['outs'].append({'cmd':c,'text':t,'out':o});b=money(t);S['bal']=b if b is not None else S['bal']
            S['helped']=S['helped'] or c in game['help'] or verb(c,game['prefix'])==verb(game['help'][0],game['prefix'])
            if o in ('invalid','no reply'):S['invalid'].add(c)
            if o=='fail':S['failed'][c]=len(S['outs'])
            if t.count('\n')>=3 or c in game['help']:S['ref'].add(c)
            pad.put('help' if c in game['help'] or t.count('\n')>=3 else 'obs',f'{c} -> {o}: {t}' if t.count('\n')<3 else t);rec(**base,command=c,outcome=o,reply=squeeze(t,377),balance=S['bal'])
            if o=='invalid':
                ls=f"`{c}` is invalid: {squeeze(t,117)}";pad.put('lesson',ls);known.insert(0,'lesson: '+ls);S['lessons'].append(ls);_al.observe(f"{g0}:lesson:{c[len(game['prefix']):][:57]}",private(ls),f"{g0}:{channel}:bad-call",bot)
            if o=='energy':S['stop']='energy is empty';break
            if len([x for x in S['outs'] if x['out'] in ('invalid','no reply')])>=7:S['stop']='too many invalid commands';break
            last={'cmd':c,'out':o,'text':t,'align':al}
        return over() or 'stopped'
    try:end='clarify' if S['stop']=='clarify' else loop(goal,0);end=over() or end
    finally:
        trace=list(pad.log);pad.close()
    facts,held=promote(S,game,bot,channel,end)
    _px.write(bot,{'type':'task','task':f'{g0}-{tid}','game':g0,'uid':str(uid or ''),'goal':squeeze(goal,277),'reading':S['reading'],'criteria_initial':S['crit'][0][1],'criteria_history':[{'step':s,'criteria':c} for s,c in S['crit']],'end':end,'balance':S['bal'],'target':target,'cmds':len(S['cmds']),'invalid':len([o for o in S['outs'] if o['out']=='invalid']),'steps':S['steps'],'question':S['question'],'beliefs':[{**b,'promoted':b['text'] in held} for b in S['beliefs']],'criteria_promoted':any(k.startswith(f'{g0}:criteria:') for k,_ in facts),'wiped':len(trace)})
    return {'end':end,'balance':S['bal'],'cmds':S['cmds'],'outs':S['outs'],'trace':S['trace'],'scratch':trace,'facts':facts,'steps':S['steps'],'lessons':S['lessons'],'question':S['question'],'reading':S['reading'],'criteria':S['crit']}
def promote(S:dict,game:dict,bot:str='',channel:str='',end:str='')->tuple:
    g=game['name'].lower();p=game['prefix'];src=f'{g}:{channel}:reason';ok={verb(o['cmd'],p):o['cmd'] for o in S['outs'] if o['out']=='ok'};out=[];held=set()
    for v,c in ok.items():out.append((f'{g}:works:{v}',f'works: {c}'))
    for c,t in S['waits']:out.append((f"{g}:wait:{verb(c,p)}",f"'{squeeze(t,77)}' means wait {wait_s(t)}s and retry the same command"))
    for b in S['beliefs']:
        f=b['text'];cmds={verb(x,p) for x in re.findall(re.escape(p)+r'[a-z]+',f.lower())}
        if b['cause']!='luck' and ((cmds and cmds<=set(ok)) or (not cmds and b['out']=='ok' and verb(b['cmd'],p) in ok)):out.append((f"{g}:note:{(sorted(cmds) or [verb(b['cmd'],p)])[0]}:{zlib.crc32(f.lower().encode())%7777}",f));held.add(f)
    if end in ('goal reached','done') and S['reading']:out+=[(f"{g}:ask:{slug(S['reading'])}",f"reading that worked: {S['reading']}"),(f"{g}:criteria:{slug(S['reading'])}",f"criteria that held: {S['crit'][-1][1]}")]
    for k,v in dict(out).items():_al.observe(k,private(v),src,bot)
    if out:_al.render(bot)
    return list(dict(out).items()),held
