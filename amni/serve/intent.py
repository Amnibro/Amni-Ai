import os,re
from amni.serve import agent_loop as _lp,agentic as _ag
def stage(name:str)->bool:return os.environ.get('AMI_STAGE_'+name.upper(),'1')=='1'
def classify(text:str,owner=None)->str:
    from amni.serve import gen_safety as _gs,havoc_play as _hp
    t=str(text or '').strip()
    if _hp.chat_only(t):return 'chat'
    if _gs.wants_image(t) and not _hp._GAMEX.search(t):return 'image'
    if _hp.game_ask(t,owner):return 'game'
    return 'unclear' if _hp._GAMEW.search(t) else 'chat'
GATE={'type':'object','properties':{'depends':{'enum':['nothing','something in context','something missing']},'reading_a':{'type':'string','maxLength':97},'reading_b':{'type':'string','maxLength':97},'conf':{'type':'integer','minimum':0,'maximum':9},'question':{'type':'string','maxLength':177}},'required':['depends','reading_a','reading_b','conf','question']}
def vague(text:str,owner=None,reply:str='')->bool:
    t=str(text or '').strip();c=classify(t,owner)
    return c=='game' or (c in ('unclear','chat') and not t.endswith('?') and (c=='unclear' or (not reply and len(re.findall(r"[A-Za-z']+",re.sub(r'@\S+','',t)))<=7)))
def gate(text:str,prior:str='',who:str='Adam',bot:str='',chat=None)->tuple:
    from amni.serve import agent_learn as _al,reason_loop as _rl
    lk='\n'.join(f"- {f['value']}" for k,f in _al.lookup(text,bot,7) if ':ask:' in k)[:777]
    st=_ag._parse_step((chat or _lp.llama())([{'role':'system','content':f"You are {who} in a group chat. You can chat, answer questions, draw images, and play the text games in this channel on your own account. Before doing anything, check that you know what the person wants. JSON only: depends (does the message point at an action, task or thing without naming it, for example with a pronoun or a vague noun? nothing = it is self-contained; something in context = yes and CONTEXT shows what; something missing = yes and CONTEXT does not show it), reading_a (the most likely concrete thing they want you to do), reading_b (the strongest DIFFERENT concrete thing they could mean; always fill it), conf (0-9: how sure you are that reading_a, not reading_b, is what they want; if both readings lead to the same action, conf is high), question (if conf is below {_rl.CONF_MIN}: one friendly question under 20 words, addressed to the person, offering both readings in plain words, without field names; else empty)."},{'role':'user','content':f"CONTEXT (recent chat, oldest first):\n{_rl.squeeze(prior,1177) or '(none)'}"+(f"\nREADINGS THAT WORKED BEFORE:\n{lk}" if lk else '')+f"\nMESSAGE: {_rl.squeeze(text,577)}"}],GATE,177,False,0.0))
    st=st if isinstance(st,dict) else {};c=min(_rl.conf(st.get('conf')),_rl.CONF_MIN-1 if st.get('depends')=='something missing' else 9)
    a,b=_rl.squeeze(st.get('reading_a'),97).rstrip('.'),_rl.squeeze(st.get('reading_b'),97).rstrip('.')
    q='' if c>=_rl.CONF_MIN else _rl.squeeze(re.sub(r'@\S+\s*','',str(st.get('question') or '')),177) or (f"Do you mean {a}, or {b}?" if a and b else 'What would you like me to do?')
    return q,{'conf':c,'reading_a':a,'reading_b':b,'question':q}
