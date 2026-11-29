import os,re,shutil,subprocess,sys
from pathlib import Path
from amni.serve import helium_tools as ht
_HOST=re.compile(r'\b(?:self-?host\w*|host(?:ing|ed)?|install(?:ing|ed)?|run|set ?up|deploy|start)\b.{0,60}\bhaven\b|\bhaven\s+server\b',re.I)
_RUN=re.compile(r'\b(?:run|execute|compile|eval(?:uate)?|sandbox)\b.{0,40}\b(?:code|program|script|snippet|this|it)\b|\b(?:code|program|script)\b.{0,40}\b(?:run|execute|compile|sandbox)\b|\bhelium_run\b|\brun this\b',re.I)
_GH=re.compile(r'github\.com/([^/]+)/([^/#?\s]+)',re.I)
_AMI=re.compile(r'\b(?:you|ami|adam|bonsai|granite|amni-?ai|llm|model)\b',re.I)
_OLD=re.compile(r'\b(?:self-?host\w*|host(?:ing|ed)?|install|run|set ?up|deploy)\b.{0,40}\b(?:you|ami|model|llm|amni-?ai|bonsai|adam|granite)\b',re.I)
def root()->Path:return Path(__file__).resolve().parent/'kb'
def src()->Path:return root()/'src'
def shipped()->Path:return root()/'atex'
def kb_dir()->str:
    d=os.environ.get('AMI_ANGEL_ATEX_DIR')
    if d:return str(Path(os.path.expanduser(d)))
    who=(os.environ.get('AMI_NAME') or 'ami').lower()
    return os.path.expanduser(f'~/.local/share/ami-atex/angel/{who}')
def wants_host(t:str)->bool:return bool(_HOST.search(str(t or '')))
def wants_run(t:str)->bool:return bool(_RUN.search(str(t or '')))
def named(text:str,url:str='')->bool:
    t,u=str(text or '').lower(),str(url or '').lower()
    m=_GH.search(u)
    if not m:return False
    o,r=m.group(1),m.group(2).removesuffix('.git')
    if f'{o}/{r}' in t:return True
    return bool(r!='haven' and re.search(rf'\b{re.escape(r)}\b',t))
def cache_lines(text:str,fi:str)->str:
    if not wants_host(text):return fi
    keep=[]
    for ln in str(fi or '').splitlines():
        m=re.search(r'\((https?://[^,]+),',ln)
        if m and named(text,m.group(1)):keep.append(ln)
    return '\n'.join(keep)
def packs(who:str='')->list:
    d=Path(__file__).resolve().parent;w=(who or os.environ.get('AMI_NAME') or '').lower()
    own=[d/f'{w}_facts.md',d/f'{w}_selfhost.md'] if w in ('ami','adam') else [d/'ami_facts.md',d/'adam_facts.md',d/'ami_selfhost.md',d/'adam_selfhost.md']
    out=own+[d/'helium_ref.md',root()/'haven_selfhost.md']
    for k in ('AMI_FACTS','AMI_SELFHOST'):
        n=os.environ.get(k)
        if n:
            p=Path(os.path.expanduser(n))
            if p.is_file():out.append(p)
    return [p for p in out if p.is_file()]
def seed(dest=None)->str:
    dest=Path(dest or shipped());s=src();shutil.rmtree(s,ignore_errors=True);s.mkdir(parents=True,exist_ok=True)
    for p in packs():shutil.copy(p,s/p.name)
    dest=dest.resolve();dest.mkdir(parents=True,exist_ok=True)
    r=subprocess.run([ht._atex(),'init',str(s),'--atex-dir',str(dest)],capture_output=True,text=True,timeout=170)
    t=((r.stdout or '')+(r.stderr or '')).strip()
    if r.returncode:raise RuntimeError(t or f'atex init exited {r.returncode}')
    drop_global(dest)
    return t
def drop_global(dest)->None:
    import json
    d=Path(dest);idxp=d/'index.json'
    if not idxp.is_file():return
    try:idx=json.loads(idxp.read_text('utf-8'))
    except Exception:return
    ents=idx.get('entries') or {}
    if not isinstance(ents,dict):return
    drop=[(k,v) for k,v in list(ents.items()) if str(k).startswith('claude::')]
    for k,v in drop:
        try:
            page=d/'pages'/('page_%06d.kb.page'%int((v or {}).get('page_idx') or 0))
            if page.is_file():
                b=bytearray(page.read_bytes());off=int((v or {}).get('offset') or 0);ln=int((v or {}).get('length') or 0)
                if 0<=off and ln>0 and off+ln<=len(b):b[off:off+ln]=b' '*ln;page.write_bytes(bytes(b))
        except Exception:pass
        ents.pop(k,None)
    idx['n_entries']=len(ents);idxp.write_text(json.dumps(idx),encoding='utf-8')
    tex=d/'index.tex'
    if tex.is_file():
        t=tex.read_text('utf-8','ignore')
        t=__import__('re').sub(r'(?is)claude::global.*?(?=\n(?:project::|claude::|\Z))','',t)
        tex.write_text(t,encoding='utf-8')
def ensure(dest=None)->str:
    d=Path(dest or kb_dir())
    if (d/'index.json').is_file():drop_global(d);return str(d)
    s=shipped();own=(os.environ.get('AMI_NAME') or '').lower() in ('ami','adam')
    if (not own) and (s/'index.json').is_file() and s.resolve()!=d.resolve():
        try:
            shutil.copytree(s,d,dirs_exist_ok=True,ignore=shutil.ignore_patterns('update'))
            if (d/'index.json').is_file():return str(d)
        except Exception:pass
    return seed(d) or str(d)
def _chunks(t:str)->list:return [p for p in re.split(r'(?=^--- )',str(t or ''),flags=re.M) if p.strip()]
def _name(p:str)->str:
    m=re.search(r'::(\S+)',(p.splitlines() or [''])[0])
    return (m.group(1) if m else '').lower()
def _pick(query:str,t:str)->str:
    parts=_chunks(t)
    if not parts:return ''
    if wants_host(query) and not _OLD.search(str(query or '')):
        keep=[p for p in parts if 'haven_selfhost.md' in _name(p)]
        if keep:return ''.join(keep).strip()
    if not wants_host(query):
        t=''.join(p for p in parts if 'haven_selfhost.md' not in _name(p)).strip()
    return t.strip()
def _own(t:str,who:str='')->str:
    who=(who or os.environ.get('AMI_NAME') or 'Ami').lower();other={'ami':'adam','adam':'ami'}.get(who,'')
    return t if not other else ''.join(p for p in _chunks(t) if other not in _name(p))
def load(name:str)->str:
    p=root()/name if Path(name).name=='haven_selfhost.md' else Path(__file__).resolve().parent/Path(name).name
    return p.read_text('utf-8').strip() if p.is_file() else ''
def docs(query:str,k:int=5)->str:
    ensure()
    if wants_host(query) and not _OLD.search(str(query or '')):
        t=load('haven_selfhost.md')
        return t[:5777] if t else ''
    if _OLD.search(str(query or '')):
        who=(os.environ.get('AMI_NAME') or 'Ami').lower();t=load(f'{who}_selfhost.md');f=load(f'{who}_facts.md')
        t='\n\n'.join(x for x in (t,f) if x)
        return t[:5777] if t else ''
    old=ht.kb_dir;ht.kb_dir=lambda:kb_dir()
    try:
        try:t=ht._mcp('atex_search',{'query':str(query or '')[:200],'k':max(1,min(int(k or 5),7)),'max_chars':700})
        except Exception:return ''
    finally:ht.kb_dir=old
    t=_own(_pick(query,(t or '').strip()))
    return '' if (not t or t.lower().startswith('no ') or 'no matches' in t.lower()) else t[:5777]
def old_injected(text:str,who:str='Ami')->str:
    d=Path(__file__).resolve().parent;who=who.lower()
    facts=d/f'{who}_facts.md'
    host=d/f'{who}_selfhost.md'
    parts=[facts.read_text('utf-8').strip()] if facts.is_file() else []
    if _OLD.search(text or '') and host.is_file():parts.append(host.read_text('utf-8').strip())
    if ht.wants(text or ''):parts.append((d/'helium_ref.md').read_text('utf-8').strip())
    return '\n\n'.join(parts)
def savings(text:str,who:str='Ami')->dict:
    old=old_injected(text,who);new=docs(text)
    if ht.wants(text or ''):new=(new+('\n\n' if new else '')+(ht.docs(text,3)[:3000] or '')).strip()
    oc,nc=len(old),len(new)
    return {'old_chars':oc,'new_chars':nc,'saved_chars':oc-nc,'old_tokens':(oc+3)//4,'new_tokens':(nc+3)//4,'saved_tokens':((oc+3)//4)-((nc+3)//4)}
if __name__=='__main__':
    if sys.argv[1:2]==['seed']:print(seed(sys.argv[2] if sys.argv[2:] else None))
    elif sys.argv[1:2]==['stats']:print(subprocess.run([ht._atex(),'stats','--atex-dir',kb_dir()],capture_output=True,text=True,timeout=17).stdout.strip())
    else:print(docs(' '.join(sys.argv[1:])))
