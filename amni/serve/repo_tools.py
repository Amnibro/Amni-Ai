import json,os,re,shutil,subprocess,threading,time
from pathlib import Path
import requests
from amni.serve import fairness as _fa
_H={'User-Agent':'AmniAI-Ami/1.0','Accept':'application/vnd.github+json'}
_TEXT=re.compile(r'\.(js|mjs|cjs|ts|tsx|jsx|json|md|txt|py|c|h|cpp|hpp|cc|rs|go|java|kt|swift|rb|php|sh|toml|yaml|yml|html|css|sql|amni|he|goose|gold|lua|cs|ini|cfg|csv)$',re.I)
_LK=threading.Lock()
_NAME=re.compile(r'^[A-Za-z0-9_.-]{1,100}$')
_GENV={**os.environ,'GIT_TERMINAL_PROMPT':'0','GIT_ASKPASS':'true','GIT_LFS_SKIP_SMUDGE':'1','GIT_CONFIG_NOSYSTEM':'1'}
_GIT=['git','-c','credential.helper=','-c','core.hooksPath=/dev/null','-c','core.fsmonitor=false','-c','protocol.allow=never','-c','protocol.https.allow=always']
def _base()->Path:
    e=os.environ.get('AMI_REPO_DIR');return Path(e) if e else (Path('/mnt/data/ami-repos') if os.path.ismount('/mnt/data') else None)
def _git(a:list,cwd:str=None,t:int=120)->str:
    x=subprocess.run([*_GIT,*a],cwd=cwd,env=_GENV,capture_output=True,text=True,timeout=t,stdin=subprocess.DEVNULL)
    if x.returncode:raise RuntimeError(x.stderr.strip()[:200])
    return x.stdout
def _du(d:Path)->int:return sum(f.stat().st_size for f in d.rglob('*') if f.is_file() and not f.is_symlink())
def local(o:str,r:str,b:str='')->Path:
    base=_base()
    if not base or not _NAME.match(o) or not _NAME.match(r) or (b and not re.match(r'^[\w./-]{1,100}$',b)) or '..' in (o,r):return None
    d=base/o/r;cap=int(os.environ.get('AMI_REPO_MAX_MB','777'))*1048576
    with _LK:
        try:
            if (d/'.git').is_dir():
                if b and _git(['rev-parse','--abbrev-ref','HEAD'],str(d)).strip()!=b:return None
                fh=d/'.git'/'FETCH_HEAD'
                if not fh.exists() or time.time()-fh.stat().st_mtime>600:
                    _git(['fetch','--depth','1','--no-tags','--no-recurse-submodules','origin',b or 'HEAD'],str(d),90);_git(['reset','--hard','-q','FETCH_HEAD'],str(d),60)
                return d
            kb=requests.get(f'https://api.github.com/repos/{o}/{r}',headers=_H,timeout=17).json().get('size')
            if kb and kb*1024>cap:return None
            d.parent.mkdir(parents=True,exist_ok=True);shutil.rmtree(d,ignore_errors=True)
            _git(['clone','--depth','1','--single-branch','--no-tags','--no-recurse-submodules',*(['--branch',b] if b else []),f'https://github.com/{o}/{r}.git',str(d)],None,150)
            if _du(d)>cap:shutil.rmtree(d,ignore_errors=True);return None
            return d
        except Exception:
            if not (d/'.git').is_dir():shutil.rmtree(d,ignore_errors=True)
            return d if (d/'.git').is_dir() else None
def _safe(d:Path,p:str)->Path:
    f=(d/p).resolve();return f if f.is_file() and str(f).startswith(str(d.resolve())+os.sep) and '.git' not in f.relative_to(d.resolve()).parts else None
def _lfiles(d:Path)->list:
    return [{'path':p,'size':f.stat().st_size} for p in _git(['ls-files','-z'],str(d)).split('\0') if p and (f:=_safe(d,p))]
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
        d=local(o,r,b)
        if d:return _from_disk(d,o,r,a,path,pattern,offset)
        b=_branch(o,r,b)
        if a=='read':
            t=_fa.clean(_raw(o,r,b,path),path);off=max(int(offset or 0),0);n=11777;c=t[off:off+n]
            if off==0:
                from amni.serve import fetch_cache as _fc;_fc.store(f'https://github.com/{o}/{r}/blob/{b}/{path}',path,t)
            return json.dumps({'repo':f'{o}/{r}','branch':b,'path':path,'total_chars':len(t),'offset':off,'next_offset':off+n if off+n<len(t) else None,'complete':off+n>=len(t),'content':c},ensure_ascii=False)
        fs=[x for x in _tree(o,r,b) if not path or x['path']==path or x['path'].startswith(path+'/')]
        if a=='grep':
            if not pattern:return 'github_repo grep needs a pattern'
            rx=re.compile(pattern,re.I);hits=[]
            for x in [x for x in fs if _TEXT.search(x['path']) and (x.get('size') or 0)<300000][:60]:
                try:t=_fa.clean(_raw(o,r,b,x['path']),x['path'])
                except Exception:continue
                hits+=[f"{x['path']}:{i}: {ln.strip()[:200]}" for i,ln in enumerate(t.split('\n'),1) if rx.search(ln)]
                if len(hits)>=77:break
            return json.dumps({'repo':f'{o}/{r}','branch':b,'pattern':pattern,'matches':hits[:77]},ensure_ascii=False)
        return json.dumps({'repo':f'{o}/{r}','branch':b,'path':path or '/','files':[f"{x['path']} ({x.get('size')} bytes)" for x in fs[:300]],'total_files':len(fs)},ensure_ascii=False)
    except Exception as e:return f'github_repo failed: {type(e).__name__}: {str(e)[:200]}'
def _from_disk(d:Path,o:str,r:str,a:str,path:str,pattern:str,offset:int)->str:
    br=_git(['rev-parse','--abbrev-ref','HEAD'],str(d)).strip();m={'repo':f'{o}/{r}','branch':br,'source':'local clone'}
    if a=='read':
        f=_safe(d,path)
        if not f:return f'github_repo failed: no such file {path}'
        t=_fa.clean(f.read_text(encoding='utf-8',errors='ignore'),path);off=max(int(offset or 0),0);n=11777
        if off==0:
            from amni.serve import fetch_cache as _fc;_fc.store(f'https://github.com/{o}/{r}/blob/{br}/{path}',path,t)
        return json.dumps({**m,'path':path,'total_chars':len(t),'offset':off,'next_offset':off+n if off+n<len(t) else None,'complete':off+n>=len(t),'content':t[off:off+n]},ensure_ascii=False)
    fs=[x for x in _lfiles(d) if not path or x['path']==path or x['path'].startswith(path+'/')]
    if a=='grep':
        if not pattern:return 'github_repo grep needs a pattern'
        rx=re.compile(pattern,re.I);hits=[]
        for x in [x for x in fs if _TEXT.search(x['path']) and x['size']<300000]:
            hits+=[f"{x['path']}:{i}: {ln.strip()[:200]}" for i,ln in enumerate(_fa.clean(_safe(d,x['path']).read_text(encoding='utf-8',errors='ignore'),x['path']).split('\n'),1) if rx.search(ln)]
            if len(hits)>=77:break
        return json.dumps({**m,'pattern':pattern,'matches':hits[:77]},ensure_ascii=False)
    return json.dumps({**m,'path':path or '/','files':[f"{x['path']} ({x['size']} bytes)" for x in fs[:300]],'total_files':len(fs)},ensure_ascii=False)
_URL=re.compile(r'https?://(?:www\.)?github\.com/[^\s<>)\]]+')
REFUSE=re.compile(r"(can(?:no|')t|cannot|unable to|not able to|don't have|do not have|no way to|couldn't)\b[^.\n]{0,60}\b(read|access|open|fetch|browse|view|see|retrieve|get to)\b[^.\n]{0,60}\b(file|link|url|repo|repository|github|code|page|source)|paste (?:the|that|your) (?:code|file)|share the (?:actual )?(?:code|file)",re.I)
def urls(text:str)->list:return [u.rstrip('.,;:!?') for u in _URL.findall(str(text or '')) if parse(u.rstrip('.,;:!?'))][:2]
def context(text:str)->str:
    out=[]
    for u in urls(text):out.append(f'## {u}\n{github_repo(u)[:12777]}')
    return '\n\n'.join(out)
