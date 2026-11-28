import json,os,threading,time,uuid
from pathlib import Path
MIN_S=30;MAX_S=86400;CAP=7
_LK=threading.Lock()
def path(home:str='')->Path:
    p=Path(os.path.expanduser(home or os.environ.get('AMI_HOME') or '~/.local/share/'+(os.environ.get('AMI_NAME') or 'ami').lower()))/'agent'/'timers.json';p.parent.mkdir(parents=True,exist_ok=True);return p
def load(home:str='')->list:
    try:return json.loads(path(home).read_text('utf-8'))
    except Exception:return []
def _save(rows:list,home:str='')->None:
    p=path(home);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(rows,ensure_ascii=False),'utf-8');os.replace(tmp,p)
def add(seconds,goal:str,home:str='',now:float=0.0,kind:str='user',**ctx)->str:
    try:s=int(seconds)
    except Exception:return 'Timer seconds must be a whole number.'
    if not MIN_S<=s<=MAX_S:return f'Timer must be between {MIN_S} seconds and 24 hours.'
    with _LK:
        rows=load(home)
        if kind=='user' and sum(r.get('kind')=='user' for r in rows)>=CAP:return f'Already {CAP} timers pending; wait for one to fire.'
        if kind!='user' and any(r.get('kind')==kind for r in rows):return f'A {kind} timer is already pending.'
        r={'id':uuid.uuid4().hex[:7],'due':(now or time.time())+s,'goal':str(goal or '')[:377],'kind':kind,**ctx};rows.append(r);_save(rows,home)
    return f"Timer {r['id']} set for {s}s: {r['goal']}"
def due(home:str='',now:float=0.0)->list:
    now=now or time.time()
    with _LK:
        rows=load(home);go=[r for r in rows if r.get('due',0)<=now]
        if go:_save([r for r in rows if r.get('due',0)>now],home)
    return go
def ticker(put,home:str='',every:float=7.0)->threading.Thread:
    def loop():
        while True:
            for r in due(home):put(r)
            time.sleep(every)
    t=threading.Thread(target=loop,daemon=True,name='agent-timers');t.start();return t
