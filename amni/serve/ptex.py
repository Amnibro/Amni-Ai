import json,os,re,time
from pathlib import Path
_SECRET=re.compile(r'(?i)\b(password|passwd|pwd|token|secret|api[_-]?key|bearer|auth(?:orization)?|cookie|session)\b(\s*[:=]\s*|\s+)\S+')
_LONG=re.compile(r'\b[A-Za-z0-9_\-+/=.]{32,}\b')
_MAIL=re.compile(r'\b[\w.+-]+@[\w-]+\.[\w.]+\b')
_AT=re.compile(r'@[A-Za-z0-9_.-]{2,37}')
def root(bot:str='')->Path:return Path(os.path.expanduser(os.environ.get('AMI_PTEX_DIR') or '~/.local/share/ami/ptex'))/re.sub(r'[^a-z0-9-]+','-',(bot or os.environ.get('AMI_NAME') or 'ami').lower())
def scrub(v):
    if isinstance(v,dict):return {k:scrub(x) for k,x in v.items() if k not in ('username','user','name','email')}
    if isinstance(v,(list,tuple)):return [scrub(x) for x in v]
    if not isinstance(v,str):return v
    t=_LONG.sub('[redacted]',_SECRET.sub(lambda m:m.group(1)+m.group(2)+'[redacted]',_MAIL.sub('[email]',v)))
    t=_AT.sub('@user',t)
    try:
        from amni.serve import priv_out as _po;t=_po.scrub(t,'user','bot')
    except Exception:pass
    return t
def write(bot:str,rec:dict)->str:
    try:
        p=root(bot)/(time.strftime('%Y-%m-%d')+'.jsonl');p.parent.mkdir(parents=True,exist_ok=True)
        r={'ts':round(time.time(),3),'bot':(bot or '').lower(),'eval':os.environ.get('AMI_PTEX_EVAL')=='1',**scrub(rec)}
        with open(p,'a',encoding='utf-8') as f:f.write(json.dumps(r,ensure_ascii=False)+'\n')
        return str(p)
    except Exception:return ''
