import os,re,time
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
