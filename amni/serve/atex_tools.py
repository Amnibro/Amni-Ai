import json,os,re,shutil,subprocess,uuid
from typing import Any,Dict,List,Tuple
_DROP={'title','examples','example','$schema','additionalProperties','default','$id','$comment','deprecated','readOnly','writeOnly'}
def on()->bool:return os.environ.get('AMNI_ATEX','1')=='1' and bool(binary())
def binary()->str:return os.environ.get('ATEX_BIN') or shutil.which('atex') or next((p for p in (os.path.expanduser('~/.local/bin/atex'),) if os.path.exists(p)),'')
def cap()->int:return int(os.environ.get('AMNI_ATEX_CAP','1700'))
def _first(s:str)->str:return (re.split(r'(?<=[.!?])\s',s.strip(),1)[0] if s else s)[:int(os.environ.get('AMNI_ATEX_DESC','177'))]
def _slim(o:Any)->Any:return {k:(_first(v) if k=='description' and isinstance(v,str) else _slim(v)) for k,v in o.items() if k not in _DROP} if isinstance(o,dict) else [_slim(x) for x in o] if isinstance(o,list) else o
def slim_tools(tools:List[Dict])->List[Dict]:return [_slim(t) for t in tools or []]
_STOP={'what','which','where','when','that','this','with','from','have','tell','about','also','right','there','their','please','could','would','should','into','does','your'}
def terms(q:str)->List[str]:return sorted({w for w in re.findall(r'[a-z0-9_]{4,}',(q or '').lower()) if w not in _STOP})
def focus(text:str,kept:str,ts:List[str])->str:
    hit=[l.strip()[:200] for l in text.split('\n') if l.strip() and l.strip() not in kept and any(t in l.lower() or (len(t)>5 and t[:5] in l.lower()) for t in ts)][:int(os.environ.get('AMNI_ATEX_FOCUS_LINES','17'))]
    return kept+('\n[amni focus: lines matching the request]\n'+'\n'.join(hit) if hit else '')
def shrink(name:str,text:str,call_id:str='',query:str='')->str:
    if not isinstance(text,str) or len(text)<=cap():return text
    ev={'tool_name':'Bash','tool_input':{'command':f'amni-tool {name}'},'tool_response':{'stdout':text,'stderr':''},'tool_use_id':re.sub(r'[^A-Za-z0-9_-]','',call_id) or uuid.uuid4().hex[:17]}
    try:
        r=subprocess.run([binary(),'hook','tool','--atex-dir',os.environ.get('ATEX_DIR',os.path.expanduser('~/.atex'))],input=json.dumps(ev).encode(),capture_output=True,timeout=17,env={**os.environ,'ATEX_TOOL_CAP':str(cap())})
        x=json.loads(r.stdout)['hookSpecificOutput']['updatedToolOutput']['stdout'] if r.stdout.strip() else text
        return focus(text,x,terms(query)) if x is not text and os.environ.get('AMNI_ATEX_FOCUS','1')=='1' else x
    except Exception:return text
def pack(messages:List[Dict],tools:List[Dict])->Tuple[List[Dict],List[Dict],Dict[str,int]]:
    names={tc.get('id'):(tc.get('function') or {}).get('name','tool') for m in messages if isinstance(m,dict) for tc in (m.get('tool_calls') or [])}
    q=next((str(m.get('content') or '') for m in reversed(messages) if isinstance(m,dict) and m.get('role')=='user'),'')
    out=[{**m,'content':shrink(names.get(m.get('tool_call_id'),m.get('name') or 'tool'),m.get('content'),m.get('tool_call_id') or '',q)} if isinstance(m,dict) and m.get('role')=='tool' else m for m in messages]
    st=slim_tools(tools)
    n=lambda x:len(json.dumps(x,ensure_ascii=False))
    return out,st,{'chars_in':n(messages)+n(tools),'chars_out':n(out)+n(st)}
