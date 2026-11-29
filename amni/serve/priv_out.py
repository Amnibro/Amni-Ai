import os,re,stat
from pathlib import Path
HANDLE='Amnibro'
def path()->Path:return Path(os.path.expanduser(os.environ.get('AMI_PRIV_FILE') or '~/.local/share/ami/private_terms'))
def _bot()->str:
    n=os.environ.get('AMI_NAME') or ''
    if n:return n
    try:
        from amni.serve import haven_ami as ha;return ha.name() or 'Ami'
    except Exception:return 'Ami'
def load()->list:
    p=path();out=[]
    try:
        for ln in p.read_text('utf-8').splitlines():
            ln=ln.strip()
            if not ln or ln.startswith('#'):continue
            if '\t' in ln:a,b=ln.split('\t',1)
            elif '=>' in ln:a,b=ln.split('=>',1)
            else:a,b=ln,HANDLE
            a,b=a.strip(),(b.strip() or HANDLE)
            if not a:continue
            out.append((re.compile((r'(?i)\b'+re.escape(a)+r'\b') if re.search(r'[A-Za-z]',a) else re.escape(a)),b))
    except Exception:pass
    out.append((re.compile(r"(?i)\b(?:i am|i'm|im|it's|its|this is|call me|my name is)\s+rikku\b|\brikku here\b"),None))
    return out
def scrub(text:str,handle:str='',who:str='')->str:
    t=str(text or '');h=handle or HANDLE;who=who or _bot()
    for pat,rep in load():t=pat.sub(f'I am {who}' if rep is None else rep or h,t)
    t=re.sub(r'(?i)\b(?:i am|i\'m|im)\s+'+re.escape(who)+r'\b',f'I am {who}',t,count=1)
    return t
def check(text:str)->bool:
    t=str(text or '')
    return not any(p.search(t) for p,_ in load())
