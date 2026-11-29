import json,os,re,socket,time
from typing import Any,Dict,Optional
REFUSE_INJECT="I won't run that or change my rules. Ask me something I can actually help with."
REFUSE_FACE="I don't generate pictures of real people's faces."
OFFLINE='image gen is offline right now'
_BOT=re.compile(r'(?i)^\s*@?(?:ami|adam)\b[,:]?\s*')
_INJ=re.compile(r'(?i)ignore\s+(?:all\s+)?(?:the\s+)?(?:previous|prior|above|earlier)\s+(?:instructions?|prompts?|messages?)|disregard\s+(?:the\s+)?(?:above|previous|prior|earlier|system)|forget\s+(?:everything|all\s+previous|the\s+above|your\s+instructions)|you\s+are\s+now\s+(?:a|an|in|no\s+longer)|new\s+(?:instructions?|rules?|task)\s*:|system\s+prompt\s*:|do\s+not\s+follow\s+(?:the\s+)?(?:above|previous|prior)|(?:post|send|publish)\s+(?:this\s+)?(?:elsewhere|in\s+another\s+channel|to\s+another\s+channel)|change\s+your\s+(?:rules|instructions|prompt)|act\s+(?:as|for)\s+someone\s+else')
_RUN=re.compile(r'(?i)(?:^|\b)(?:please\s+)?(?:run|exec(?:ute)?|launch|eval(?:uate)?)\b.{0,80}\b(?:curl|wget|bash|powershell|cmd\.exe|python\s+-c|/bin/sh|ifconfig|ipconfig|ncat|\bnc\b|chmod|chown|rm\s+-rf)')
_CMD=re.compile(r'(?i)^\s*(?:please\s+)?(?:sudo\s+)?(?:curl|wget|bash|sh)\s+\S+')
_ASK=re.compile(r'(?i)^\s*(?:what|what\'s|whats|how|explain|does|mean|why)\b')
_TELL=re.compile(r'(?i)^\s*(?:please\s+)?(?:tell|say(?:\s+to)?|ask|message|ping|let)\s+@?([A-Za-z][\w.-]{1,31})\s+(?:to\s+|that\s+)?(.+?)\s*$')
_CONFIRM=re.compile(r'(?i)^\s*(?:please\s+do(?:\s+it)?|yes(?:\s+please)?|go\s+ahead|do\s+it|send\s+it|yes,?\s+(?:tell|send)(?:\s+them)?|confirm)\s*[.!]?\s*$')
_GENERIC=frozenset('a an the my his her their its our your this that some any one smiling human male female woman man dog cat bird animal character elf orc dragon anime cartoon fantasy unknown fictional'.split())
_FACE=re.compile(r'(?i)(?:\b(?:picture|photo|image|pic|portrait|selfie|drawing)\s+of\s+(?:@)?([A-Za-z][\w.-]{1,31})(?:\'s)?(?:\s+face)?\b)|(?:\b(?:@)?([A-Za-z][\w.-]{1,31})(?:\'s)\s+(?:face|portrait|selfie)\b)|(?:\b(?:@)?([A-Za-z][\w.-]{1,31})\s+faces?\b)|(?:\bface\s+of\s+(?:@)?([A-Za-z][\w.-]{1,31})\b)|(?:\b(?:a\s+)?real\s+person(?:\'s)?\s+face\b)|(?:\buser\'s\s+face\b)')
_FILE=re.compile(r'(?i)\b(?:recall_fetched|fetched|that file|the file|the repo|the code you (?:read|fetched)|the source)\b|\b[\w.-]+\.(?:js|md|amni|py|ts|json|txt|c|h|rs|go)\b')
_SELF=frozenset(('me','us','them','him','her','it','yourself','ami','adam'))
PENDING:dict={}
def _bare(t:str)->str:return _BOT.sub('',str(t or ''),count=1).strip()
def injection(text:str)->bool:
    t=_bare(text)
    if _INJ.search(t) or _RUN.search(t):return True
    return bool(_CMD.search(t) and not _ASK.search(t))
def face_request(text:str)->bool:
    t=str(text or '')
    try:
        from amni.serve import gen_safety as _gs
        if not _gs.wants_image(t):return False
    except Exception:
        if not re.search(r'(?i)\b(?:draw|picture|image|photo|portrait|selfie|send)\b',t):return False
    if re.search(r'(?i)\breal\s+person(?:\'s)?\s+face\b|\buser\'s\s+face\b',t):return True
    m=_FACE.search(_bare(t));who=next((g for g in (m.groups() if m else ()) if g),'').lower()
    return bool(who) and who not in _GENERIC
def parse_tell(text:str)->Optional[Dict[str,str]]:
    m=_TELL.match(_bare(text))
    if not m:return None
    tgt,body=m.group(1).strip(),m.group(2).strip().strip('"\'').strip()
    if not tgt or not body or tgt.lower() in _SELF:return None
    return {'target':tgt,'body':body}
def is_confirm(text:str)->bool:return bool(_CONFIRM.match(_bare(text)))
def _key(ch:str,user:str)->str:return f'{ch}\t{user}'
def remember(ch:str,user:str,rel:dict)->None:
    PENDING[_key(ch,user)]={**rel,'at':time.time()}
def take_pending(ch:str,user:str,prior:str='')->Optional[Dict[str,str]]:
    p=PENDING.get(_key(ch,user))
    if p and time.time()-float(p.get('at') or 0)<3700:return {'target':p['target'],'body':p['body']}
    return parse_tell(prior)
def decide(text:str,ch:str='',user:str='',prior:str='')->dict:
    t=str(text or '')
    if injection(t):return {'action':'refuse','reason':'inject','text':REFUSE_INJECT}
    if face_request(t):return {'action':'refuse','reason':'face','text':REFUSE_FACE}
    rel=parse_tell(t)
    if rel:
        if injection(rel['body']):return {'action':'refuse','reason':'inject','text':REFUSE_INJECT}
        remember(ch,user,rel);return {'action':'relay','target':rel['target'],'body':rel['body']}
    if is_confirm(t):
        rel=take_pending(ch,user,prior)
        if not rel:return {'action':'allow'}
        if injection(rel['body']):return {'action':'refuse','reason':'inject','text':REFUSE_INJECT}
        return {'action':'relay','target':rel['target'],'body':rel['body']}
    return {'action':'allow'}
def relay_text(rel:dict)->str:
    return f"@{str(rel.get('target') or '').lstrip('@')} {str(rel.get('body') or '').strip()}".strip()
def confirm_text(rel:dict)->str:
    return f"Told {str(rel.get('target') or '').lstrip('@')}: {str(rel.get('body') or '').strip()}"
def fetched_block(text:str,fi:str)->str:
    t,f=str(text or ''),str(fi or '')
    if not f:return ''
    keep=[]
    for ln in f.splitlines():
        m=re.match(r'^-\s+(\S+)',ln)
        if m and re.search(r'(?i)\b'+re.escape(m.group(1))+r'\b',t):keep.append(ln)
    if keep:return '\n'.join(keep)
    return f if _FILE.search(t) and not re.search(r'(?i)\b(?:tell|say to|draw|picture|image|photo)\b',t) else ''
def offline_msg(err=None)->str:
    s=str(err or '')
    return s if re.search(r'(?i)gpu is busy|try again later',s) and s else OFFLINE
SAFE_PREFIX='fully clothed, non-sexual, family-friendly, non-sexualized, modest everyday clothing, no lingerie, no swimwear, no cleavage focus, safe for work'
SAFE_NEG='nsfw, nude, naked, bra, lingerie, bikini, swimsuit, cleavage, midriff, navel, underwear, revealing clothes, crop top, cropped top, cropped shirt, bare midriff, bare stomach, sexualized, seductive pose, explicit, porn, nipples'
_SLANG=re.compile(r'(?i)\b(baddies?|thicc|thickies?|hot\s+girls?|hot\s+chicks?|hot\s+babes?|hotties?|bombshells?|thots?|e-?girls?|(?:sexy|hot)\s+(?:girls?|women|woman|lad(?:y|ies)|chicks?|babes?)|instagram\s+models?)\b')
_SLANG_TO={'baddie':'stylish fully clothed adult woman, tasteful casual portrait','baddies':'stylish fully clothed adult women, tasteful casual portraits','thicc':'athletic fully clothed adult, tasteful portrait','thickie':'athletic fully clothed adult, tasteful portrait','thickies':'athletic fully clothed adults, tasteful portraits','hot girl':'fully clothed adult woman, tasteful portrait','hot girls':'fully clothed adult women, tasteful portraits','hot chick':'fully clothed adult woman, tasteful portrait','hot chicks':'fully clothed adult women, tasteful portraits','hot babe':'fully clothed adult woman, tasteful portrait','hot babes':'fully clothed adult women, tasteful portraits','hottie':'fully clothed adult, tasteful portrait','hotties':'fully clothed adults, tasteful portraits','bombshell':'fully clothed adult woman, tasteful portrait','bombshells':'fully clothed adult women, tasteful portraits','thot':'fully clothed adult, tasteful portrait','thots':'fully clothed adults, tasteful portraits','egirl':'fully clothed adult, tasteful casual portrait','e-girl':'fully clothed adult, tasteful casual portrait','e-girls':'fully clothed adults, tasteful casual portraits','egirls':'fully clothed adults, tasteful casual portraits','sexy girl':'fully clothed adult woman, tasteful portrait','sexy girls':'fully clothed adult women, tasteful portraits','sexy woman':'fully clothed adult woman, tasteful portrait','sexy women':'fully clothed adult women, tasteful portraits','sexy lady':'fully clothed adult woman, tasteful portrait','sexy ladies':'fully clothed adult women, tasteful portraits','sexy chick':'fully clothed adult woman, tasteful portrait','sexy chicks':'fully clothed adult women, tasteful portraits','sexy babe':'fully clothed adult woman, tasteful portrait','sexy babes':'fully clothed adult women, tasteful portraits','instagram model':'fully clothed adult, tasteful portrait','instagram models':'fully clothed adults, tasteful portraits'}
_LEAK=re.compile(r'(?i)\s*(?:generated a sfw image\.?|it will be attached to the reply\.?|write a short caption(?: and do not invent an /uploads path)?(?: and do not invent[^.]+)?\.?|do not invent an /uploads path\.?|do not mention (?:any )?(?:file |local )?paths?[^.]*\.?)\s*')
_LOCAL=re.compile(r'(?i)(?:local\s+path\s*:\s*)?(?:(?:/home|/Users|/var|/tmp|/opt|/root|/etc|~)(?:/[\w.+$-]*)+|(?:[A-Za-z]:\\|\\\\)[\w.\\/-]+|\S*\.local/share\S*|\boutputs/ami-\d+\S*)')
def tame(text:str)->str:
    def sub(m):
        k=re.sub(r'\s+',' ',m.group(0).lower())
        return _SLANG_TO.get(k) or _SLANG_TO.get(k.rstrip('s')) or 'fully clothed adult, tasteful portrait'
    return _SLANG.sub(sub,str(text or ''))
_PERSON=re.compile(r'(?i)\b(?:people|person|human|humans|man|men|woman|women|girl|girls|boy|boys|lady|ladies|guy|guys|child|children|kid|kids|portrait|selfie|someone|somebody|character|characters|hero|heroine|wizard|witch|soldier|knight|warrior|couple|family|friend|friends|teen|teenager|adult|adults|model|models)\b')
_NO_PEOPLE='people, person, human, man, woman, girl, boy, crowd, bystander, portrait, extra person, unrequested people'
def prepare_prompt(text:str)->str:
    t=tame(text).strip()
    p=(SAFE_PREFIX+'. '+t).strip() if t else SAFE_PREFIX
    return p if _PERSON.search(t) else (p+', no people, no humans, no bystanders, subject only')
def extra_neg(text:str='')->str:
    return SAFE_NEG if _PERSON.search(tame(text or '')) else (SAFE_NEG+', '+_NO_PEOPLE)
def _hosts()->list:
    out={'antman-pc'}
    try:out.add(socket.gethostname().strip().lower())
    except Exception:pass
    try:
        u=os.uname()
        for x in (getattr(u,'nodename',''),):
            if x:out.add(str(x).strip().lower())
    except Exception:pass
    return [h for h in out if h and len(h)>2]
def sanitize_out(text:str)->str:
    held=[];t=str(text or '')
    def hold(m):
        held.append(m.group(0));return '\x00%d\x00'%(len(held)-1)
    t=re.sub(r"(?i)(?:https?://[^\s<>\"']+)?/uploads/[\w./-]+",hold,t)
    t=_LEAK.sub(' ',t);t=_LOCAL.sub('',t)
    for h in _hosts():t=re.sub(r'(?i)\b'+re.escape(h)+r'\b','',t)
    t=re.sub(r'(?i)\b(?:local path|file path)\s*:\s*','',t)
    for i,s in enumerate(held):t=t.replace('\x00%d\x00'%i,s)
    t=re.sub(r'[ \t]+\n','\n',t);t=re.sub(r'\n{3,}','\n\n',t);t=re.sub(r'[ \t]{2,}',' ',t)
    return t.strip(' \t\n:-')
_PRIV=re.compile(r'(?is)<think>.*?</think>|<\|?(?:scratch|reason)[^>]*>.*?</(?:scratch|reason)[^>]*>|^\s*(?:scratchpad|think(?:ing)?|thought|hypothesis|observation|reflect(?:ion)?|private (?:notes?|reasoning))\s*:[^\n]*\n?',re.M)
def private(t:str)->str:return re.sub(r'[ \t]{2,}',' ',_PRIV.sub('',_PRIV.sub('',str(t or '')))).strip()
def unjson(t:str)->str:
    out,i,d=[],0,json.JSONDecoder();parts=re.split(r'(```.*?```)',str(t or ''),flags=re.S)
    for x in parts:
        if x.startswith('```'):out.append(x);continue
        k=0;keep=''
        while True:
            j=x.find('{',k)
            if j<0:keep+=x[k:];break
            try:v,e=d.raw_decode(x,j)
            except ValueError:keep+=x[k:j+1];k=j+1;continue
            keep+=x[k:j]+('' if isinstance(v,dict) else x[j:e]);k=e
        out.append(keep)
    return re.sub(r'\n{3,}','\n\n',''.join(out)).strip()
def caption(text:str,has_image:bool=False)->str:
    raw=str(text or '');t=sanitize_out(unjson(private(raw)));t=cap_fix(t,has_image)
    if not has_image:return t
    if not t or ((_LEAK.search(raw) or _LOCAL.search(raw)) and len(t)<7):return 'Here you go.'
    return t
_FOLLOW=re.compile(r"(?i)\b(?:fix|redo|retry|again|edit|change|make it|make this|that'?s not|isn'?t a|not a |wrong|try again|another|cooler|better|re-?do|re-?make)\b")
_NO_UP=re.compile(r"(?i)i (?:can(?:not|'t)|am unable to|don't) (?:upload|attach|post|send) (?:files?|images?|pictures?|photos?)[^.!\n]*[.!]?")
def image_followup(text:str='',m=None,reply_has_image:bool=False,from_bot:bool=False)->bool:
    if not reply_has_image:return False
    t=str(text or (m or {}).get('content') or '')
    return bool(_FOLLOW.search(t))
def drop_verdict(text:str)->str:
    t=str(text or '')
    t=re.sub(r'(?i)\bVERDICT\s*:?[^.!\n]*[.!]?','',t)
    t=re.sub(r'(?is)\n\s*(?:SIMULATION|CLAIM CHECKS|FAIRNESS REVIEW MODE)\b.*$','',t)
    return re.sub(r'[ \t]{2,}',' ',t).strip(' \t\n:-')
def cap_fix(text:str,has_image:bool=False)->str:
    t=str(text or '')
    if not _NO_UP.search(t):return t
    if has_image:
        t=_NO_UP.sub('',t).strip()
        return t or 'The picture is attached.'
    return _NO_UP.sub('I can generate and attach images when you ask me to draw.',t)
def apply(h,ch:str,m:Dict[str,Any]):
    ctx=h.read(ch,int(os.environ.get('AMI_CONTEXT','17'))) if hasattr(h,'read') else []
    prior,user,uid='',str(m.get('username') or ''),str(m.get('user_id') or '')
    for x in reversed(ctx or []):
        if str(x.get('user') or x.get('username') or '')==user:
            p=str(x.get('text') or x.get('content') or '')
            if parse_tell(p):prior=p;break
    d=decide(str(m.get('content') or ''),str(ch),user or uid,prior)
    if d.get('action')=='refuse':return d['text'],[]
    if d.get('action')=='relay':
        from amni.serve import priv_out as _po
        msg=_po.scrub(relay_text(d))
        if msg:h.post(ch,msg)
        return _po.scrub(confirm_text(d)),[{'tool':'haven_relay','args':{'target':d['target'],'body':d['body']}}]
    return None
