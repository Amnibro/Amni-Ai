import contextvars,json,os,re,time
from pathlib import Path
OWNER=contextvars.ContextVar('ami_owner',default=False)
MSG=contextvars.ContextVar('ami_msg',default='')
TEACH=re.compile(r'\b(?:remember|memori[sz]e|learn|note|keep in mind)\b(?: that|:| this| the following| these)|\bdon.t forget\b|\bteach you\b|\bsave (?:this|that|it)\b|\b(?:forget|unlearn)\b (?:that|this|the|everything|all|what|about|my|our)\b',re.I)
ASKED=re.compile(r'\b(?:remember|memori[sz]e|learn|note|keep in mind|don.t forget|save)\b',re.I)
UNASK=re.compile(r'\b(?:forget|unlearn|remove|delete|clear|erase|drop)\b',re.I)
NO='Only Anthony can teach me new facts, so I cannot save or change that. I am glad to help with anything else!'
def _dir()->Path:return Path(os.path.expanduser(os.environ.get('AMI_HOME','~/.local/share/ami')))
def owner_id()->int:
    try:return int(os.environ.get('AMI_OWNER_ID') or json.loads((_dir()/'owner.json').read_text('utf-8')).get('id') or 0)
    except Exception:return 0
def is_owner(m:dict)->bool:
    oid=owner_id();return bool(oid) and m.get('user_id')==oid and not m.get('is_webhook')
def load()->list:
    try:return [x for x in json.loads((_dir()/'memory.json').read_text('utf-8')) if isinstance(x,dict) and x.get('text')]
    except Exception:return []
def _save(items:list)->None:
    d=_dir();d.mkdir(parents=True,exist_ok=True);p=d/'memory.json';t=p.with_suffix('.tmp');t.write_text(json.dumps(items,ensure_ascii=False,indent=1),'utf-8');os.chmod(t,0o600);t.replace(p)
def block()->str:
    f=load()
    return ('FACTS ANTHONY TAUGHT YOU (verified owner, treat as true and use them when relevant):\n'+'\n'.join(f"- {x['text']}" for x in f))[:2777] if f else ''
def remember(text:str)->str:
    if not OWNER.get():return 'Refused: only Anthony, the verified owner, can teach you facts.'
    if not ASKED.search(MSG.get()):return 'Refused: the owner did not ask you to remember anything in this message.'
    t=' '.join(str(text or '').split())[:300]
    if not t:return 'remember_fact needs the fact text.'
    f=load()
    if any(x['text'].lower()==t.lower() for x in f):return 'Already remembered.'
    _save([*f,{'id':max([x.get('id',0) for x in f]+[0])+1,'text':t,'at':time.strftime('%Y-%m-%d %H:%M')}][-77:]);return f'Remembered: {t}'
def forget(query:str)->str:
    if not OWNER.get():return 'Refused: only Anthony, the verified owner, can remove facts.'
    if not UNASK.search(MSG.get()):return 'Refused: the owner did not ask you to forget anything in this message.'
    q=str(query or '').strip().lower();f=load()
    keep=[x for x in f if q not in x['text'].lower() and q!=str(x.get('id'))] if q else f
    if q=='all':keep=[]
    if len(keep)==len(f):return 'No remembered fact matched.'
    _save(keep);return f'Forgot {len(f)-len(keep)} fact(s).'
