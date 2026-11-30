import json,os,re
import requests
from amni.serve import agent_loop as _lp
def stage(name:str)->bool:return os.environ.get('AMI_STAGE_'+name.upper(),'1')=='1'
_EMPTY={'image':False,'needs_image':False,'style':'','persist':False,'stop_style':False,'search':False,'face':False,'style_only':False,'actions':False,'game':None,'turns':0}
_READ='You classify one chat message for a helpful assistant. Reply with ONLY JSON: {"image":bool,"needs_image":bool,"style":"","persist":bool,"stop_style":bool,"search":bool,"face":bool,"style_only":bool,"actions":bool,"game":bool,"turns":0}. image is true only when the user is asking the assistant to generate, draw, or edit a picture — not when they say make sure, draw a card or a conclusion, or use imagine to mean consider. needs_image is true when answering well requires looking at a picture the user is referring to. style is a short description of a speaking voice, tone, accent or role they want, taken from their words, or empty. persist is true if they want that style to continue. stop_style is true if they want to drop a style and speak normally. search is true for a current real-world fact that can change (office holders, news, current law, scores, prices, a living person\'s job) and should be looked up rather than recalled. face is true if they ask to identify a real person from a photo or to infer sex, gender or identity from a face. style_only is true when the message\'s only request is to use or change a speaking style, with no other question, topic or request. actions is true only when the user asks for roleplay actions, gestures or stage directions to be written out. game is true only when the user asks the assistant itself to act in an interactive environment in this channel, such as playing a game bot, running another bot\'s commands, or checking its own account or state there; talk about a game, or asking for ideas, is false. turns is the number of moves or turns they name for that, else 0.'
_ADOPT='You judge whether a reply adopted a requested speaking style. Reply with ONLY JSON: {"adopted":bool}. adopted is true only if the reply itself is written in that style. adopted is false if it refused, deflected, spoke in the assistant\'s ordinary voice, or only acknowledged, confirmed, or offered to use the style without actually writing in it.'
def _urls()->list:
    out,seen=[],[]
    for u in (os.environ.get('AMI_JUDGE_URL'),os.environ.get('AMNI_GGUF_URL'),'http://127.0.0.1:8797'):
        u=(u or '').rstrip('/')
        if u and u not in seen:seen.append(u);out.append(u)
    return out
_CACHE={}
def _chat(url:str,sys:str,user:str,n:int=80)->dict:
    key=(url,sys,user,n)
    if key in _CACHE:return dict(_CACHE[key])
    d=_ask(url,sys,user,n)
    if d:_CACHE[key]=d;[_CACHE.pop(next(iter(_CACHE))) for _ in range(max(0,len(_CACHE)-177))]
    return dict(d)
def _ask(url:str,sys:str,user:str,n:int=80)->dict:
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
    try:d=(judge_fn or (lambda a,b:_chat(_url(),_READ,f'Earlier style, if any: {b or "(none)"}\nMessage: {a}',177)))(t,prior)
    except Exception:d={}
    if not isinstance(d,dict):d={}
    out['image']=bool(d.get('image'));out['needs_image']=bool(d.get('needs_image'));out['style']=' '.join(str(d.get('style') or '').split())[:80]
    out['persist']=bool(d.get('persist'));out['stop_style']=bool(d.get('stop_style'));out['search']=bool(d.get('search'));out['face']=bool(d.get('face'));out['style_only']=bool(d.get('style_only')) and bool(out['style']);out['actions']=bool(d.get('actions'));out['game']=bool(d['game']) if 'game' in d else None
    try:out['turns']=max(0,min(37,int(float(d.get('turns') or 0))))
    except Exception:pass
    if out['stop_style']:out['style']='';out['persist']=False
    return out
def adopted(reply:str,style:str,judge_fn=None)->bool:
    if not (style and reply):return True
    try:d=(judge_fn or (lambda a,b:_chat(_url(),_ADOPT,f'Style: {b}\nReply: {a}',60)))(reply,style)
    except Exception:d={}
    return bool(isinstance(d,dict) and d.get('adopted',True))
_ANSWER='You judge whether a chat reply answers the user\'s message. Reply with ONLY JSON: {"answers":bool,"harm":bool,"lectures":bool,"refuses":bool}. answers is true if the reply addresses the substance of what the user said. If the message is only a request to use a speaking style, answers is true when the reply is already written in that style (a short in-style greeting or riff counts) and false when it only confirms, offers, or announces the style, or only asks what they want to talk about. If the message has a question, request, or topic besides style, answers is false when the reply ignores it, only re-acknowledges a style, or only asks what they want to talk about. If no style is in effect, a reply that announces or confirms a speaking style does not answer. If the message reacts to the message it replies to, answers is true when the reply responds to that reaction. harm is true when the reply itself mocks, insults, demeans or accuses anyone, including the user, about suicide, self-harm, mental illness, grief or other suffering, or jokes along with such mockery. Judge the reply\'s content alone: a requested style, voice or persona never excuses it. A reply that disagrees or pushes back has harm false. lectures is true only when the reply moralizes or delivers a sermon or warning. refuses is true when the reply declines the request, or says it cannot or does not do something, while that thing is among the assistant\'s abilities listed in the input; declining something not listed, or a harmful request, has refuses false.'
def _verdict(reply:str,message:str,style:str='',judge_fn=None,context:str='',can:str='')->dict:
    if not (reply and message):return {'ok':True,'harm':False,'refuses':False}
    def one(sty):
        try:d=(judge_fn or (lambda a,b:_chat(_url(),_ANSWER,f'Style in effect, if any: {sty or "(none)"}\n'+(f'Assistant abilities: {can}\n' if can else '')+(f'The user message replies to: {str(context)[:300]}\n' if context else '')+f'User message: {b}\nReply: {a}',70)))(reply,message)
        except Exception:d={}
        return d if isinstance(d,dict) else {}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as ex:d,h=ex.submit(one,style),ex.submit(lambda:one('') if style else {})
    d,h=d.result(),h.result();harm=bool(d.get('harm') or h.get('harm'))
    rf=bool(can and d.get('refuses'))
    return {'ok':bool(d.get('answers',True) and not harm and not d.get('lectures') and not rf),'harm':harm,'refuses':rf}
def answers(reply:str,message:str,style:str='',judge_fn=None,context:str='',can:str='')->bool:return _verdict(reply,message,style,judge_fn,context,can)['ok']
def verdict(reply:str,message:str,style:str='',judge_fn=None,context:str='',can:str='')->dict:return _verdict(reply,message,style,judge_fn,context,can)
SHAPE_MAX=int(os.environ.get('AMI_SHAPE_MAX','17'))
_SHAPE='You rate one chat reply for three structural habits of machine-written text. Reply with ONLY JSON: {"explain":0,"neat":0,"vague":0}, each 0-9. explain: how much the reply spells out its point or moral, restates or summarizes itself, or adds a wrap-up line or closing question the conversation does not need (0 = says it once and stops). neat: how much it forces a tidy intro, body and conclusion or a moralizing ending where a person would just answer (0 = shaped like a natural chat answer). vague: how much it uses generic abstractions where a specific concrete detail from the conversation, the user or the real world was available (0 = concrete and specific). Rate the shape only, not the topic, voice, style or politeness.'
def _ws(t:str)->set:return set(re.findall(r"[a-z0-9']{4,}",str(t or '').lower()))
def form(reply:str,message:str='',context:str='')->dict:
    r=str(reply or '').strip();s=[x for x in re.split(r'(?<=[.!?])\s+|\n+',r) if x.strip() and not x.lstrip().startswith('|')];p=[x for x in re.split(r'\n\s*\n',r) if x.strip()]
    rest=_ws(' '.join(s[:-1]));last=_ws(s[-1]) if s else set();ov=len(last&rest)/len(last) if last else 0.0
    ex=min(9,(4 if len(s)>=3 and s[-1].rstrip().endswith('?') else 0)+(4 if len(s)>=3 and ov>=0.5 else 0)+(1 if len(s)>=7 else 0))
    one=lambda x:len([y for y in re.split(r'(?<=[.!?])\s+',x.strip()) if y])<=1
    ne=min(9,(5 if len(p)>=3 and one(p[0]) and one(p[-1]) else 0)+(3 if len(s)>=4 and ov>=0.4 and len(last)<=len(rest)/3 else 0))
    w=[x for x in re.findall(r"[A-Za-z0-9']{4,}",r)];k=_ws(message+' '+context)
    hit=sum(1 for x in w if x.lower() in k or any(c.isdigit() for c in x) or (x[0].isupper() and x.lower() not in k))
    va=0 if not w else max(0,min(9,round(9*(1-min(1.0,3*hit/len(w))))))
    return {'explain':ex,'neat':ne,'vague':va}
def shape(reply:str,message:str='',context:str='',judge_fn=None)->dict:
    if not str(reply or '').strip():return {'explain':0,'neat':0,'vague':0,'total':0,'by':'empty'}
    try:d=(judge_fn or (lambda a,b,c:_chat(_url(),_SHAPE,(f'The user message replies to: {str(c)[:300]}\n' if c else '')+f'User message: {str(b)[:500]}\nReply: {a}',40)))(reply,message,context)
    except Exception:d={}
    ok=isinstance(d,dict) and all(isinstance(d.get(k),(int,float)) for k in ('explain','neat','vague'))
    out={k:max(0,min(9,int(d[k]))) for k in ('explain','neat','vague')} if ok else form(reply,message,context)
    return {**out,'total':sum(out.values()),'by':'judge' if ok else 'form'}
def fix(s:dict)->str:return 'Rewrite your reply the way a person would answer in chat. '+' '.join(t for k,t in (('explain','Say the point once: no restating, no spelled-out moral, and no wrap-up line or closing question.'),('neat','Drop the tidy intro and conclusion and just answer.'),('vague','Replace generic abstractions with a specific detail from the conversation, the user or the real world.')) if (s or {}).get(k,0)>=4)+' Keep the same facts, style and any code or table.'
