import json,os,re,subprocess,threading,time
from pathlib import Path
DAY=86400;PROMOTE_N=3;PROMOTE_S=DAY;EXPIRE_S=7*DAY
_LK=threading.Lock()
def root(bot:str='')->Path:
    p=Path(os.path.expanduser(os.environ.get('AMI_LEARN_DIR') or '~/.local/share/ami-atex/learned'))/(bot or os.environ.get('AMI_NAME') or 'ami').lower();p.mkdir(parents=True,exist_ok=True);return p
def load(bot:str='')->dict:
    try:return json.loads((root(bot)/'facts.json').read_text('utf-8'))
    except Exception:return {}
def _log(bot:str,ev:dict)->None:
    with open(root(bot)/'changes.log','a',encoding='utf-8') as f:f.write(json.dumps(ev,ensure_ascii=False)+'\n')
def _save(bot:str,d:dict)->None:
    p=root(bot)/'facts.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,indent=1),'utf-8');os.replace(tmp,p)
def observe(key:str,value:str,source:str,bot:str='',now:float=0.0)->str:
    now=now or time.time();key=str(key)[:177];value=str(value)[:377]
    with _LK:
        d=load(bot);f=d.get(key)
        if f is None:d[key]={'value':value,'source':source,'first_seen':now,'last_confirmed':now,'confirmations':1,'contradictions':0,'tier':'transient'};ev='new'
        elif f['value']==value:f['confirmations']+=1;f['last_confirmed']=now;f['source']=source;ev='confirm'
        else:
            f['contradictions']+=1;ev='contradict'
            if f['tier']=='permanent':f['tier']='transient';_log(bot,{'at':now,'key':key,'event':'demote','why':'contradicted','old':f['value'],'new':value})
            if f['contradictions']>=f['confirmations']:d[key]={'value':value,'source':source,'first_seen':now,'last_confirmed':now,'confirmations':1,'contradictions':0,'tier':'transient'};ev='replace'
        _save(bot,d)
    _log(bot,{'at':now,'key':key,'event':ev,'value':value,'source':source});return ev
def pin(key:str,value:str,source:str,bot:str='',now:float=0.0)->str:
    ev=observe(key,value,source,bot,now)
    with _LK:
        d=load(bot);f=d[str(key)[:177]];f.update(value=str(value)[:377],tier='permanent',contradictions=0,last_confirmed=now or time.time());_save(bot,d)
    _log(bot,{'at':now or time.time(),'key':key,'event':'pin','source':source});render(bot);return ev
def validate(bot:str='',now:float=0.0,recheck=None)->list:
    now=now or time.time()
    if recheck:
        try:recheck()
        except Exception as e:_log(bot,{'at':now,'event':'recheck_failed','why':f'{type(e).__name__}: {str(e)[:177]}'})
    out=[]
    with _LK:
        d=load(bot)
        for k,f in list(d.items()):
            if f['tier']=='transient' and f['contradictions']==0 and f['confirmations']>=PROMOTE_N and f['last_confirmed']-f['first_seen']>=PROMOTE_S:f['tier']='permanent';out.append((k,'promote'))
            elif f['tier']=='transient' and now-f['last_confirmed']>EXPIRE_S:d.pop(k);out.append((k,'expire'))
        _save(bot,d)
    for k,e in out:_log(bot,{'at':now,'key':k,'event':e})
    render(bot);return out
def render(bot:str='')->str:
    r=root(bot);src=r/'src';src.mkdir(exist_ok=True);d=load(bot)
    (src/'learned.md').write_text(''.join(f"--- ::{k}\n{k}: {f['value']} (tier {f['tier']}, confirmed {f['confirmations']}x, contradicted {f['contradictions']}x, source {f['source']})\n" for k,f in sorted(d.items())),'utf-8')
    try:
        out=subprocess.run([os.environ.get('AMI_ATEX_BIN') or os.path.expanduser('~/.local/bin/atex'),'init',str(src),'--atex-dir',str(r/'kb')],capture_output=True,text=True,timeout=77).stdout.strip()
        from amni.serve.kb_tools import drop_global;drop_global(r/'kb');return out
    except Exception as e:return f'atex init failed: {type(e).__name__}'
def lookup(query:str,bot:str='',k:int=7,prefix:str='')->list:
    q=set(re.findall(r'[a-z0-9]+',str(query or '').lower()));d=load(bot)
    sc=[(len(q&set(re.findall(r'[a-z0-9]+',(key+' '+f['value']).lower())))+(0.5 if f['tier']=='permanent' else 0),key,f) for key,f in d.items() if key.startswith(prefix)]
    return [(key,f) for s,key,f in sorted(sc,key=lambda x:-x[0]) if s>=1][:k]
def lines(query:str,bot:str='',k:int=7)->str:return '\n'.join(f"- {key}: {f['value']} ({f['tier']})" for key,f in lookup(query,bot,k))
