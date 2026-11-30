import contextvars,json,os,re,time
from pathlib import Path
from amni.serve import fairness as _fa
CH=contextvars.ContextVar('ami_channel',default='desk')
def _home()->Path:
    p=Path(os.environ.get('AMI_FETCH_DIR') or '~/.local/share/ami/fetched').expanduser();p.mkdir(parents=True,exist_ok=True);return p
def _idx()->dict:
    try:return json.loads((_home()/'index.json').read_text(encoding='utf-8'))
    except Exception:return {}
def _put(d:dict)->None:
    f=_home()/'index.json';f.write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8');os.chmod(f,0o600)
def _atex(name:str,args:dict)->str:
    from amni.serve import helium_tools as ht
    old=ht.kb_dir;ht.kb_dir=lambda:str(_home()/'atex')
    try:return ht._mcp(name,args,17)
    finally:ht.kb_dir=old
def _key(ch:str,path:str)->str:return f'{ch}/{path}'
def store(url:str,path:str,text:str,ch:str='')->None:
    ch=ch or CH.get();k=_key(ch,path or url)
    try:
        f=_home()/(re.sub(r'\W+','_',k)[:120]+'.txt');f.write_text(text,encoding='utf-8');os.chmod(f,0o600)
        try:_atex('atex_remember',{'key':k,'text':text[:400000]})
        except Exception:pass
        d=_idx();d.setdefault(ch,{})[k]={'name':(path or url).rsplit('/',1)[-1],'path':path,'url':url,'chars':len(text),'at':time.strftime('%H:%M'),'file':f.name};_put(d)
    except Exception:pass
def index(ch:str='')->str:
    e=list(_idx().get(ch or CH.get(),{}).values())[-9:]
    return '\n'.join(f"- {x['name']} ({x['url']}, {x['chars']} chars, fetched {x['at']})" for x in e)
def recall(name:str,offset:int=0,ch:str='')->str:
    ch=ch or CH.get();n=str(name or '').lower().strip();e=_idx().get(ch,{})
    hit=[(k,v) for k,v in e.items() if n and (n==v['name'].lower() or n in k.lower() or n in v['url'].lower())]
    if not hit:return 'recall_fetched: nothing by that name was fetched in this channel. Recently fetched: '+(index(ch) or 'nothing')+'. Fetch it with github_repo or web_fetch.'
    k,v=hit[-1];t=''
    try:
        from amni.serve import repo_tools as rt;pr=rt.parse(v['url']);d=rt.local(pr[0],pr[1]) if pr and v['path'] else None;f=rt._safe(d,v['path']) if d else None;t=f.read_text(encoding='utf-8',errors='ignore') if f else ''
    except Exception:t=''
    try:
        if not t:
            t=_atex('atex_recall',{'key':'manual::'+k,'max_chars':400000})
            t='' if len(t)<v['chars']*0.9 else t
    except Exception:t=''
    if not t:
        try:t=(_home()/v['file']).read_text(encoding='utf-8')
        except Exception:return 'recall_fetched: stored copy missing, fetch it again.'
    t=_fa.clean(t,v['path'] or v['name']);SEEN.append(t);off=max(int(offset or 0),0);c=t[off:off+11777]
    return json.dumps({'name':v['name'],'url':v['url'],'path':v['path'],'total_chars':len(t),'offset':off,'next_offset':off+11777 if off+11777<len(t) else None,'complete':off+11777>=len(t),'content':c},ensure_ascii=False)
SEEN:list=[]
def _n(s:str)->str:return re.sub(r'\s+','',s)
def unseen(a:str,extra:str='',skip=())->list:
    c=_n(''.join(SEEN)+extra)
    if not c:return []
    skip={str(x).lower() for x in (skip or ())}
    qs=[ln for lang,b in re.findall(r'```([^\n]*)\n(.*?)```',a,re.S) if (lang or '').split()[0].lower() not in skip for ln in b.split('\n')]+re.findall(r'`([^`\n]{20,})`',a)
    ok=[x.strip() for x in qs if len(_n(x))>=14 and not x.strip().startswith(('//','#','...','*','/*')) and '...' not in x and _n(x) not in c]
    return list(dict.fromkeys(ok+_fa.comment_quotes(qs+re.findall(r'["“]([^"”\n]{14,})["”]',a),c)))[:5] if _fa.ON[0] else ok[:5]
def repo_url(text:str,ch:str='')->str:
    from amni.serve import repo_tools as rt
    u=rt.urls(text)
    if u:return u[0]
    e=list(_idx().get(ch or CH.get(),{}).values());return e[-1]['url'] if e else ''
def facts(extra:str='')->str:
    from collections import Counter
    out=[]
    for m in re.finditer(r'\[([-\d.,_\s]{15,})\]',''.join(SEEN)+extra):
        try:v=[float(x.replace('_','')) for x in m.group(1).split(',') if x.strip()]
        except ValueError:continue
        if len(v)>=8:
            c=Counter(v);s=sum(v);g=lambda f:sum(n for k,n in c.items() if f(k))
            out.append(f"array of {len(v)} numbers {m.group(1).strip()[:200]}: counts per value {dict(sorted(c.items()))}; sum {s:g}; mean {s/len(v):.4g}; wins (value above 1): {g(lambda k:k>1)}, ties (exactly 1): {g(lambda k:k==1)}, losses (value below 1, zeros included): {g(lambda k:k<1)}, zeros: {g(lambda k:k==0)}")
    return '\n'.join(out[:3])
