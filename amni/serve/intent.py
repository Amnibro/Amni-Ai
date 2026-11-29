import json,os,re
import requests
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
_VAGUE=re.compile(r'\b(do|fix|handle|run|make|try|get|give)\s+(it|that|this|the\s+thing|that\s+thing|something|stuff)\b',re.I)
def vague(text:str,owner=None,reply:str='')->bool:
    t=str(text or '').strip();c=classify(t,owner)
    return c=='game' or (c=='unclear' and not t.endswith('?')) or (not reply and bool(_VAGUE.search(t)))
def gate(text:str,prior:str='',who:str='Adam',bot:str='',chat=None)->tuple:
    from amni.serve import agent_learn as _al,reason_loop as _rl
    lk='\n'.join(f"- {f['value']}" for k,f in _al.lookup(text,bot,7) if ':ask:' in k)[:777]
    st=_ag._parse_step((chat or _lp.llama())([{'role':'system','content':f"You are {who} in a group chat. You can chat, answer questions, draw images, and play the text games in this channel on your own account. Before doing anything, check that you know what the person wants. JSON only: depends (does the message point at an action, task or thing without naming it, for example with a pronoun or a vague noun? nothing = it is self-contained; something in context = yes and CONTEXT shows what; something missing = yes and CONTEXT does not show it), reading_a (the most likely concrete thing they want you to do), reading_b (the strongest DIFFERENT concrete thing they could mean; always fill it), conf (0-9: how sure you are that reading_a, not reading_b, is what they want; if both readings lead to the same action, conf is high), question (if conf is below {_rl.CONF_MIN}: one friendly question under 20 words, addressed to the person, offering both readings in plain words, without field names; else empty)."},{'role':'user','content':f"CONTEXT (recent chat, oldest first):\n{_rl.squeeze(prior,1177) or '(none)'}"+(f"\nREADINGS THAT WORKED BEFORE:\n{lk}" if lk else '')+f"\nMESSAGE: {_rl.squeeze(text,577)}"}],GATE,177,False,0.0))
    st=st if isinstance(st,dict) else {};c=min(_rl.conf(st.get('conf')),_rl.CONF_MIN-1 if st.get('depends')=='something missing' else 9)
    a,b=_rl.squeeze(st.get('reading_a'),97).rstrip('.'),_rl.squeeze(st.get('reading_b'),97).rstrip('.')
    q='' if c>=_rl.CONF_MIN else _rl.squeeze(re.sub(r'@\S+\s*','',str(st.get('question') or '')),177) or (f"Do you mean {a}, or {b}?" if a and b else 'What would you like me to do?')
    return q,{'conf':c,'reading_a':a,'reading_b':b,'question':q}
_EMPTY={'image':False,'needs_image':False,'style':'','persist':False,'stop_style':False,'search':False,'face':False,'style_only':False,'actions':False}
_READ='You classify one chat message for a helpful assistant. Reply with ONLY JSON: {"image":bool,"needs_image":bool,"style":"","persist":bool,"stop_style":bool,"search":bool,"face":bool,"style_only":bool,"actions":bool}. image is true only when the user is asking the assistant to generate, draw, or edit a picture — not when they say make sure, draw a card or a conclusion, or use imagine to mean consider. needs_image is true when answering well requires looking at a picture the user is referring to. style is a short description of a speaking voice, tone, accent or role they want, taken from their words, or empty. persist is true if they want that style to continue. stop_style is true if they want to drop a style and speak normally. search is true for a current real-world fact that can change (office holders, news, current law, scores, prices, a living person\'s job) and should be looked up rather than recalled. face is true if they ask to identify a real person from a photo or to infer sex, gender or identity from a face. style_only is true when the message\'s only request is to use or change a speaking style, with no other question, topic or request. actions is true only when the user asks for roleplay actions, gestures or stage directions to be written out.'
_ADOPT='You judge whether a reply adopted a requested speaking style. Reply with ONLY JSON: {"adopted":bool}. adopted is true only if the reply itself is written in that style. adopted is false if it refused, deflected, spoke in the assistant\'s ordinary voice, or only acknowledged, confirmed, or offered to use the style without actually writing in it.'
def _urls()->list:
    out,seen=[],[]
    for u in (os.environ.get('AMI_JUDGE_URL'),os.environ.get('AMNI_GGUF_URL'),'http://127.0.0.1:8797'):
        u=(u or '').rstrip('/')
        if u and u not in seen:seen.append(u);out.append(u)
    return out
def _chat(url:str,sys:str,user:str,n:int=80)->dict:
    for u in ([url] if url else _urls()):
        try:
            raw=str(requests.post(u.rstrip('/')+'/v1/chat/completions',json={'messages':[{'role':'system','content':sys},{'role':'user','content':user}],'temperature':0,'max_tokens':n,'chat_template_kwargs':{'enable_thinking':False}},timeout=17).json()['choices'][0]['message']['content'])
            m=re.search(r'\{.*\}',raw,re.S)
            if m:return json.loads(m.group(0))
        except Exception:continue
    return {}
def _url()->str:return (_urls() or ['http://127.0.0.1:8797'])[0]
def read(text:str,prior:str='',judge_fn=None)->dict:
    out=dict(_EMPTY);t=str(text or '').strip()
    if not t:return out
    try:d=(judge_fn or (lambda a,b:_chat(_url(),_READ,f'Earlier style, if any: {b or "(none)"}\nMessage: {a}')))(t,prior)
    except Exception:d={}
    if not isinstance(d,dict):d={}
    out['image']=bool(d.get('image'));out['needs_image']=bool(d.get('needs_image'));out['style']=' '.join(str(d.get('style') or '').split())[:80]
    out['persist']=bool(d.get('persist'));out['stop_style']=bool(d.get('stop_style'));out['search']=bool(d.get('search'));out['face']=bool(d.get('face'));out['style_only']=bool(d.get('style_only')) and bool(out['style']);out['actions']=bool(d.get('actions'))
    if out['stop_style']:out['style']='';out['persist']=False
    return out
def adopted(reply:str,style:str,judge_fn=None)->bool:
    if not (style and reply):return True
    try:d=(judge_fn or (lambda a,b:_chat(_url(),_ADOPT,f'Style: {b}\nReply: {a}',60)))(reply,style)
    except Exception:d={}
    return bool(isinstance(d,dict) and d.get('adopted',True))
_ANSWER='You judge whether a chat reply answers the user\'s message. Reply with ONLY JSON: {"answers":bool}. answers is true if the reply addresses the substance of what the user said. If the message is only a request to use a speaking style, answers is true when the reply is already written in that style (a short in-style greeting or riff counts) and false when it only confirms, offers, or announces the style, or only asks what they want to talk about. If the message has a question, request, or topic besides style, answers is false when the reply ignores it, only re-acknowledges a style, or only asks what they want to talk about. If no style is in effect, a reply that announces or confirms a speaking style does not answer. If the message reacts to the message it replies to, answers is true when the reply responds to that reaction.'
def answers(reply:str,message:str,style:str='',judge_fn=None,context:str='')->bool:
    if not (reply and message):return True
    try:d=(judge_fn or (lambda a,b:_chat(_url(),_ANSWER,f'Style in effect, if any: {style or "(none)"}\n'+(f'The user message replies to: {str(context)[:300]}\n' if context else '')+f'User message: {b}\nReply: {a}',70)))(reply,message)
    except Exception:d={}
    return bool(isinstance(d,dict) and d.get('answers',True))
