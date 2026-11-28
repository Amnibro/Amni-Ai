import json,os,re,time
from pathlib import Path
from amni.serve import agent_learn as _al,agent_loop as _lp,agent_timers as _tm,agent_web as _wb,havoc_play as _hp,helium_tools as _ht
VALIDATE_S=7*3600
_ADMIN={'crew','botchannel','console','delete','remote','pfp','link','keys','id','status','energy','blowup','explode','boom','remind','reminder','snooze','cooldown'}
_CMD=re.compile(r'(?i)\?([a-z]{2,17})((?:\s+(?:<[^>]{1,27}>|\[[^\]]{1,27}\]))*)')
_CD=re.compile(r'(?i)(?:wait|again in|cooldown\D{0,7}|in)\s+((?:\d+\s*(?:h|hr|hours?|m|min|minutes?|s|sec|seconds?)\b\s*){1,3})')
_BAL=re.compile(r'(?i)\b(?:balance|wallet|bank|cash)\b[^\d\n]{0,17}\$?([\d,]{1,17})|\b(?:has|have)\s+\$?([\d,]{1,17})\s*(?:coins?|cash|dollars|\$)')
_SPINS=re.compile(r'(?i)(\d+)\s+free spins?')
_WIN=re.compile(r'(?i)\b(?:won|earned|got|received)\s+\$?([\d,]{1,17})\s*(coins?|cash|dollars)?')
def bot()->str:return _hp._bot()
def _sp()->Path:
    p=_tm.path().with_name('state.json');return p
def state()->dict:
    try:return json.loads(_sp().read_text('utf-8'))
    except Exception:return {}
def _put(d:dict)->None:
    p=_sp();t=p.with_suffix('.tmp');t.write_text(json.dumps(d,ensure_ascii=False),'utf-8');os.replace(t,p)
def secs(t:str)->int:return sum(int(n)*{'h':3600,'m':60,'s':1}[u[0].lower()] for n,u in re.findall(r'(\d+)\s*([hmsHMS])',t or ''))
def parse(ch:str,cmd:str,text:str,now:float=0.0)->dict:
    now=now or time.time();d=state();s=d.setdefault(str(ch),{'cooldowns':{},'last':[]});t=str(text or '');src=f'havoc:{ch}:{cmd}';b=bot()
    s['last']=(s.get('last') or [])[-2:]+[{'cmd':cmd,'text':t[:277],'at':now}]
    m=_BAL.search(t)
    if m:s['balance']=(m.group(1) or m.group(2)).replace(',','')
    m=_SPINS.search(t)
    if m:s['free_spins']=int(m.group(1))
    m=_CD.search(t)
    if m and secs(m.group(1)):s['cooldowns'][cmd]=now+secs(m.group(1));_al.observe(f'havoc:cooldown:{cmd}',m.group(1).strip(),src,b,now)
    if cmd.startswith('?help'):
        for n,args in _CMD.findall(t):
            if n.lower() not in _hp._GIFT|_ADMIN:_al.observe(f'havoc:command:{n.lower()}',('?'+n.lower()+' '+args.strip()).strip(),src,b,now)
    elif t and not _hp._BAD.search(t):
        _al.observe(f"havoc:command:{cmd[1:].split(' ')[0]}",'works: '+cmd,src,b,now)
        m=_WIN.search(t)
        if m:_al.observe(f"havoc:payout:{cmd}:{m.group(1).replace(',','')}",f"{cmd} paid {m.group(1)} {m.group(2) or 'coins'}",src,b,now)
    d['_help_ch']=str(ch) if cmd.startswith('?help') else d.get('_help_ch','');_put(d);return s
def pinned(ch:str,now:float=0.0)->str:
    now=now or time.time();s=state().get(str(ch)) or {}
    cd={k:int(v-now) for k,v in (s.get('cooldowns') or {}).items() if v>now}
    return '\n'.join(x for x in [f"Your Havoc balance: {s['balance']}" if s.get('balance') else '',f"Free wheel spins left: {s['free_spins']}" if s.get('free_spins') is not None else '','Cooldowns (seconds left): '+', '.join(f'{k} {v}' for k,v in cd.items()) if cd else '','Last Havoc outputs: '+' | '.join(f"{x['cmd']} -> {x['text'][:177]}" for x in s.get('last') or []) if s.get('last') else '',f"Summary: {s['summary']}" if s.get('summary') else ''] if x)
def _track(fn,ch):
    def run(**a):
        n=len(getattr(_hp.CTX,'outs',None) or []);out=fn(**a)
        for o in (getattr(_hp.CTX,'outs',None) or [])[n:]:parse(ch,o['cmd'],o['text'])
        return out
    return run
def tools(h,ch:str,msg:dict,owner:bool=False)->list:
    def read(limit:int=7):
        from amni.serve import haven_ami as ha
        return '\n'.join(f"[{x['id']}] {x['user']}: {x['text'][:277]}" for x in h.read(ch,max(1,min(int(limit),17))) if str(x.get('user') or '').lower() not in ha.peers())
    def timer(seconds:int,goal:str,command:str=''):
        c,e=_hp.resolve(command,owner) if command else ('','')
        return e or _tm.add(seconds,goal,channel=str(ch),command=c,msg=str((msg or {}).get('content') or ''),user_id=(msg or {}).get('user_id'),owner=bool(owner),reply_to=(msg or {}).get('id'),depth=int((msg or {}).get('_depth') or 0)+1) if int((msg or {}).get('_depth') or 0)<7 else 'Timer chain limit reached (7).'
    def helps(topic:str=''):
        cmd,e=_hp.resolve('help '+topic.strip().lstrip('?') if topic else 'help',owner)
        return e or _hp.play(cmd,ch)
    return [_lp.tool('play_havoc','Post one real Havoc command as yourself and return Havoc reply. If Havoc suggests a command, it runs it too.',{'command':{'type':'string','maxLength':47}},['command'],_track(lambda command:_hp.play(command,ch),ch)),
        _lp.tool('havoc_help','Run ?help or ?help <command> to learn real commands, args and cooldowns.',{'topic':{'type':'string','maxLength':27}},[],_track(helps,ch)),
        _lp.tool('haven_read','Read the latest channel messages, including Havoc replies.',{'limit':{'type':'integer','minimum':1,'maximum':17}},[],read),
        _lp.tool('set_timer','Do something later, e.g. after a cooldown: seconds 30..86400, goal, optional Havoc command.',{'seconds':{'type':'integer','minimum':30,'maximum':86400},'goal':{'type':'string','maxLength':177},'command':{'type':'string','maxLength':47}},['seconds','goal'],timer),
        _lp.tool('helium_run','Run code in the offline 7 s sandbox (helium default, goose, python, c, cpp).',{'code':{'type':'string','maxLength':2777},'lang':{'type':'string','maxLength':17}},['code'],lambda code,lang='helium':_ht.run(code,lang)),
        _lp.tool('browse','Read a public web page (read-only, no logins, private networks blocked).',{'url':{'type':'string','maxLength':377}},['url'],_wb.browse),
        _lp.tool('calc','Exact arithmetic.',{'expression':{'type':'string','maxLength':177}},['expression'],lambda expression:__import__('amni.serve.server_tools',fromlist=['calc']).calc(expression))]
def verify(text:str,obs:list)->str:
    bad=_hp.invented(text)
    if bad:return bad
    if _hp._copies(text,getattr(_hp.CTX,'outs',None) or []) or _hp._SELF.search(text or '') or _hp._DENY.search(text or ''):return "Do not paste Havoc's text, a [id] Name: line, or deny your account. Say the outcome in your own words."
    seen=' '.join(str(o.get('out','')) for o in obs)+' '+str(getattr(_hp.CTX,'msg','') or '')
    nums=[n for n in re.findall(r'\d[\d,]{1,}',text or '') if n.replace(',','') not in seen.replace(',','')]
    return f"These numbers are not in any tool output: {', '.join(nums[:7])}. Only state numbers you observed." if nums else ''
def run(h,ch:str,msg:dict,owner:bool=False,system:str='',chat=None,ctx:int=0)->tuple:
    goal=f"{(msg or {}).get('username') or 'Someone'} says: {(msg or {}).get('content') or ''}\nPlay Havoc for real with your own account and answer them. Use at most one command. Your plan must be one line saying how that command answers their request; if no command serves it, give final with a plain text reply instead."
    fx=_al.lines(str((msg or {}).get('content') or '')+' havoc command',bot())
    from amni.serve import intent as _in
    sch=_in.stage('schema');txt=str((msg or {}).get('content') or '');sel=[t for t in tools(h,ch,msg,owner) if not sch or t['name'] in ('play_havoc','havoc_help')+(('set_timer',) if re.search(r'(?i)\b(?:later|remind|timer|cooldown|after|in \d+\s*(?:s|m|h))',txt) else ())]
    chat=_in.thinking(chat or _lp.llama()) if _in.stage('think') else chat
    r=_lp.run(goal+(f'\n\nLEARNED FACTS:\n{fx}' if fx else ''),sel,chat,system,lambda:pinned(ch),verify,ctx=ctx or _lp.n_ctx(),summary=(state().get(str(ch)) or {}).get('summary',''),need_tool=not sch,max_calls=1 if sch else 0)
    outs=getattr(_hp.CTX,'outs',None) or []
    if r['memory']:d=state();d.setdefault(str(ch),{'cooldowns':{},'last':[]})['summary']=r['memory'][-777:];_put(d)
    _hp.CTX.abstained=sch and not outs and not r['obs']
    a=r['answer'] or _hp.summary(outs) or next((o['out'] for o in reversed(r['obs'])),'') or 'I could not finish that Havoc move.'
    a=_in.check(a,txt,bot().title()) if _in.stage('check') and os.environ.get('AMNI_GGUF_URL') and (outs or r['obs']) else a
    return a,[{'tool':x['tool'],'args':x['args'],'ms':x.get('ms'),'rejected':x.get('rejected',False)} for x in r['trace']],r
def fire(h,t:dict,chat=None)->tuple:
    if t.get('kind')=='validate':return validate(h),[],{}
    ch=t.get('channel');m={'content':t.get('msg') or '','user_id':t.get('user_id'),'username':'timer','id':t.get('reply_to'),'_depth':t.get('depth',1)}
    _hp.bind(h,ch,m,bool(t.get('owner')))
    if t.get('command'):
        o=_track(lambda command:_hp.play(command,ch),ch)(command=t['command'])
        a=_hp.summary(getattr(_hp.CTX,'outs',None) or []) or o
    else:a,_,_=run(h,ch,{**m,'content':t.get('goal') or ''},bool(t.get('owner')),'',chat)
    r=h.post(ch,a,t.get('reply_to'));return a,r,t
def validate(h=None,now:float=0.0)->list:
    ch=state().get('_help_ch')
    def again():
        if h is not None and ch:_hp.bind(h,ch,{'content':'?help'},False);t=_hp._send(h,ch,'?help');parse(ch,'?help',t)
    out=_al.validate(bot(),now,again if h is not None and ch else None);_tm.add(VALIDATE_S,'validate learned Havoc facts',kind='validate');return out
def learned()->set:return {k.split(':')[-1] for k,f in _al.load(bot()).items() if k.startswith('havoc:command:') and f['contradictions']==0}-_hp._GIFT-_ADMIN
