import json,re
import requests
_H={'User-Agent':'AmniAI-Ami/1.0','Accept':'application/vnd.github+json'}
_TEXT=re.compile(r'\.(js|mjs|cjs|ts|tsx|jsx|json|md|txt|py|c|h|cpp|hpp|cc|rs|go|java|kt|swift|rb|php|sh|toml|yaml|yml|html|css|sql|amni|he|goose|gold|lua|cs|ini|cfg|csv)$',re.I)
def parse(url:str)->tuple:
    m=re.match(r'https?://(?:www\.)?github\.com/([^/\s]+)/([^/\s#?]+?)(?:\.git)?(?:/(tree|blob)/([^/\s#?]+)(?:/([^\s#?]*))?)?/?(?:[#?].*)?$',str(url or '').strip())
    return (m.group(1),m.group(2),m.group(4) or '',(m.group(5) or '').strip('/'),m.group(3) or '') if m else ()
def is_repo_url(url:str)->bool:return bool(parse(url))
def _branch(o:str,r:str,b:str)->str:return b or requests.get(f'https://api.github.com/repos/{o}/{r}',headers=_H,timeout=17).json()['default_branch']
def _tree(o:str,r:str,b:str)->list:
    d=requests.get(f'https://api.github.com/repos/{o}/{r}/git/trees/{b}?recursive=1',headers=_H,timeout=27).json()
    if 'tree' not in d:raise RuntimeError(str(d.get('message') or 'no tree'))
    return [x for x in d['tree'] if x.get('type')=='blob']
def _raw(o:str,r:str,b:str,p:str)->str:
    x=requests.get(f'https://raw.githubusercontent.com/{o}/{r}/{b}/{p}',headers={'User-Agent':_H['User-Agent']},timeout=27)
    if x.status_code!=200:raise RuntimeError(f'{x.status_code} for {p}')
    return x.content.decode('utf-8','ignore')
def github_repo(url:str,action:str='',path:str='',pattern:str='',offset:int=0)->str:
    o=_github_repo(url,action,path,pattern,offset)
    from amni.serve import fetch_cache as _fc;_fc.SEEN.append(o);return o
def _github_repo(url:str,action:str='',path:str='',pattern:str='',offset:int=0)->str:
    p=parse(url)
    if not p:return 'github_repo needs a public github.com URL like https://github.com/owner/repo or .../tree/main/src or .../blob/main/file.js'
    o,r,b,sub,kind=p;a=(action or ('read' if kind=='blob' else 'tree')).lower();path=(path or ('' if kind=='blob' and a!='read' else sub)).strip('/')
    try:
        b=_branch(o,r,b)
        if a=='read':
            t=_raw(o,r,b,path);off=max(int(offset or 0),0);n=11777;c=t[off:off+n]
            if off==0:
                from amni.serve import fetch_cache as _fc;_fc.store(f'https://github.com/{o}/{r}/blob/{b}/{path}',path,t)
            return json.dumps({'repo':f'{o}/{r}','branch':b,'path':path,'total_chars':len(t),'offset':off,'next_offset':off+n if off+n<len(t) else None,'complete':off+n>=len(t),'content':c},ensure_ascii=False)
        fs=[x for x in _tree(o,r,b) if not path or x['path']==path or x['path'].startswith(path+'/')]
        if a=='grep':
            if not pattern:return 'github_repo grep needs a pattern'
            rx=re.compile(pattern,re.I);hits=[]
            for x in [x for x in fs if _TEXT.search(x['path']) and (x.get('size') or 0)<300000][:60]:
                try:t=_raw(o,r,b,x['path'])
                except Exception:continue
                hits+=[f"{x['path']}:{i}: {ln.strip()[:200]}" for i,ln in enumerate(t.split('\n'),1) if rx.search(ln)]
                if len(hits)>=77:break
            return json.dumps({'repo':f'{o}/{r}','branch':b,'pattern':pattern,'matches':hits[:77]},ensure_ascii=False)
        return json.dumps({'repo':f'{o}/{r}','branch':b,'path':path or '/','files':[f"{x['path']} ({x.get('size')} bytes)" for x in fs[:300]],'total_files':len(fs)},ensure_ascii=False)
    except Exception as e:return f'github_repo failed: {type(e).__name__}: {str(e)[:200]}'
_URL=re.compile(r'https?://(?:www\.)?github\.com/[^\s<>)\]]+')
REFUSE=re.compile(r"(can(?:no|')t|cannot|unable to|not able to|don't have|do not have|no way to|couldn't)\b[^.\n]{0,60}\b(read|access|open|fetch|browse|view|see|retrieve|get to)\b[^.\n]{0,60}\b(file|link|url|repo|repository|github|code|page|source)|paste (?:the|that|your) (?:code|file)|share the (?:actual )?(?:code|file)",re.I)
def urls(text:str)->list:return [u.rstrip('.,;:!?') for u in _URL.findall(str(text or '')) if parse(u.rstrip('.,;:!?'))][:2]
def context(text:str)->str:
    out=[]
    for u in urls(text):out.append(f'## {u}\n{github_repo(u)[:12777]}')
    return '\n\n'.join(out)
