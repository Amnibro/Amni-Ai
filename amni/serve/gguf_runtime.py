"""Talk to a GGUF server (llama-server or Ollama) with Adam's prompt + facts.

Does not replace the Granite bake. Activate with AMNI_GEN_BACKEND=gguf
or POST /models/activate.
"""
import json,os,urllib.request,urllib.error
from typing import Dict,Iterator,List,Optional,Tuple
from amni.serve.emergency import respond as _em_respond,detect as _em_detect,guard as _em_guard,guard_stream as _em_stream
from amni.serve import adam_t_client as _at
RAY_MODEL='adam:ray-v19j2-clean'
def backend_name()->str:
    return (os.environ.get('AMNI_GEN_BACKEND') or os.environ.get('AMNI_GGUF_BACKEND') or 'bake').strip().lower()
def enabled()->bool:
    return backend_name() in ('gguf','ollama','llama','ray')
def server_url()->str:
    if backend_name()=='ollama':
        return (os.environ.get('AMNI_OLLAMA_URL') or 'http://127.0.0.1:11434').rstrip('/')
    return (os.environ.get('AMNI_GGUF_URL') or os.environ.get('LLAMA_SERVER_URL') or 'http://127.0.0.1:8787').rstrip('/')
def model_id()->str:
    if backend_name()=='ray':return (os.environ.get('AMNI_RAY_MODEL') or RAY_MODEL).strip()
    return (os.environ.get('AMNI_GGUF_MODEL') or os.environ.get('AMNI_OLLAMA_MODEL') or 'qwen38-27b-aggressive').strip()
def native_tools()->bool:return enabled() and backend_name()!='ray' and os.environ.get('AMNI_NATIVE_TOOLS','1')=='1'
def tool_body(body:dict)->Tuple[dict,dict]:
    from amni.serve import atex_tools as _ax
    a=_ax.on() and body.get('amni_atex',True) is not False
    msgs,tools,st=_ax.pack(body.get('messages') or [],body.get('tools') or []) if a else (body.get('messages') or [],body.get('tools') or [],{})
    keep={k:v for k,v in body.items() if k in ('tool_choice','parallel_tool_calls','temperature','top_p','top_k','max_tokens','max_completion_tokens','stop','seed','response_format','stream_options')}
    return {**keep,'model':model_id(),'messages':msgs,**({'tools':tools} if tools else {}),'chat_template_kwargs':{'enable_thinking':bool(body.get('amni_think',False))}},{'atex':bool(a),**st}
def _lift_tools(r:dict)->dict:
    from amni.serve.tool_protocol import parse_tool_calls,strip_tool_calls,build_openai_tool_calls,leaks_tool_markup
    ch=(r.get('choices') or [{}])[0];m=ch.get('message') if isinstance(ch,dict) else {};m=m or {};raw=m.get('content') or '';tcs=list(m.get('tool_calls') or []);parsed=parse_tool_calls(raw)
    if parsed and not tcs:
        tcs=build_openai_tool_calls(parsed);m['tool_calls']=tcs
        if isinstance(ch,dict):ch['finish_reason']='tool_calls'
    if tcs or leaks_tool_markup(raw):
        vis=strip_tool_calls(raw);m['content']=vis if vis else None
    if isinstance(ch,dict):ch['message']=m
    return r
def chat_tools(body:dict)->dict:
    b,st=tool_body(body);r=_post(server_url()+'/v1/chat/completions',{**b,'stream':False},timeout=int(os.environ.get('AMNI_GGUF_TIMEOUT','1700')));r['amni_atex']=st;r['amni_tier']='tier_gguf_tools';return _lift_tools(r)
def chat_tools_stream(body:dict)->Iterator[bytes]:
    b,_=tool_body(body)
    with urllib.request.urlopen(urllib.request.Request(server_url()+'/v1/chat/completions',data=json.dumps({**b,'stream':True}).encode('utf-8'),headers={'Content-Type':'application/json'}),timeout=int(os.environ.get('AMNI_GGUF_TIMEOUT','1700'))) as resp:
        yield from resp
def _post(url:str,body:dict,timeout:int=300)->dict:
    data=json.dumps(body).encode('utf-8')
    req=urllib.request.Request(url,data=data,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))
def health()->Dict:
    if backend_name()=='ray':
        from amni.compute.ray_field import engine
        e=engine();return {'ok':os.path.exists(e.path),'backend':'ray','model':model_id(),'pack':e.path,'loaded':e.ready,'arch':e.arch,**({'adam_t':_at.client().status()} if _at.on() else {})}
    url=server_url()
    try:
        req=urllib.request.Request(url+'/health' if backend_name()!='ollama' else url+'/api/tags')
        with urllib.request.urlopen(req,timeout=3) as resp:
            raw=resp.read().decode('utf-8')
        return {'ok':True,'url':url,'backend':backend_name(),'model':model_id(),'probe':raw[:200]}
    except Exception as e:
        return {'ok':False,'url':url,'backend':backend_name(),'model':model_id(),'error':str(e)[:200]}
def _messages(system:str,message:str,history:Optional[List[Tuple[str,str]]],facts:Optional[List[str]])->List[Dict]:
    sys=system or 'You are Adam.'
    if facts:
        sys+='\n\nFacts below this line are true — use them.\n'+'\n'.join(f'- {f}' for f in facts[:8])
    msgs=[{'role':'system','content':sys}]
    for u,a in (history or [])[-6:]:
        msgs.append({'role':'user','content':u})
        msgs.append({'role':'assistant','content':a})
    msgs.append({'role':'user','content':message})
    return msgs
_qa=[None]
def _ray_guide(e,message:str):
    from amni.compute.ray_qa import QA,guide,DEFAULT_QA
    p=os.environ.get('AMNI_RAY_QA',DEFAULT_QA)
    if not os.path.exists(p):return None
    _qa[0]=_qa[0] or QA(p);return guide(e,_qa[0],message,full=True)
_learned=[None]
def _cite(title:str,url:str='')->str:return 'Wikipedia'+(f' — {title}' if title else '')
def _ray_learned(message:str):
    try:
        from amni.compute.ray_learn import Learned
        _learned[0]=_learned[0] or Learned();return _learned[0].find(message)
    except Exception:return None
def _rchat(message:str,history=None,user=None,session=None,e=None,fb=True):
    try:
        from amni.compute.rchat import reply
        r=reply(message,history,session=session or user,e=e,fb=fb);return r['out'] if r else None
    except Exception:return None
def _rknow(message:str)->tuple:
    try:
        from amni.compute.rknow import ask,askq,factq
        return ask(message),factq(message,True) or askq(message)
    except Exception:return None,False
def _factq(message:str)->bool:
    try:
        from amni.compute.rknow import factq
        return factq(message,True)
    except Exception:return False
def _chatq(message:str,history=None,fg:bool=False)->bool:
    try:
        from amni.compute.rchat import chatty
        return os.environ.get('AMNI_RCHAT','1')=='1' and os.environ.get('AMNI_RCHAT_ROUTE','1')=='1' and chatty(message,history,fg)
    except Exception:return False
def _memq(m:str,history=None,user=None)->bool:
    from amni.serve.user_memory import turn
    return turn(m,history,user,dry=True)['route']
def _ray_stream(message:str,history=None,max_new_tokens:int=512,do_sample:bool=True,user=None,session=None)->Iterator[str]:
    from amni.compute.ray_field import engine;from amni.serve.user_memory import turn
    mem=turn(message,history,user,session);prompt=mem['pre']+''.join(f'User: {u.strip()}\nAdam: {a.strip()}\n\n' for u,a in mem['hist'])+f'User: {message.strip()}\nAdam:'
    if mem['reply']:yield mem['reply'];return
    ma=(lambda r:r[0] if r and r[1]>=float(os.environ.get('AMNI_MATH_MIN_CONF','0.6')) else None)(__import__('amni.math.answer',fromlist=['answer']).answer(message)) if os.environ.get('AMNI_MATH','1')=='1' else None
    if ma:yield ma;return
    e=engine();getattr(e,'impl','')=='rust' and e.load()
    from amni.compute.ray_learn import learn,Learned,PERSONAL
    gd=os.environ.get('AMNI_RKNOW_FACT_GUARD','1')=='1';fg=gd and _factq(message);ch=_chatq(message,mem['hist'],fg)
    if getattr(e,'v19',False) and mem['route'] and not ch and not (fg and not mem['pre'] and not mem['hist']):yield from e.stream(prompt,max_bytes=int(os.environ.get('AMNI_RAY_MEM_BYTES','240')),temp=float(os.environ.get('AMNI_RAY_MEM_TEMP','1.0')),topk=int(os.environ.get('AMNI_RAY_MEM_TOPK','1')),stop=('\n\n','\nUser:','\nAdam:'),veto=os.environ.get('AMNI_RAY_MEM_VETO','0')=='1',**({'lock':os.environ.get('AMNI_RAY_MEM_LOCK','1')=='1','stop_sentence':os.environ.get('AMNI_RAY_MEM_STOP_SENTENCE','1')=='1','rep':float(os.environ.get('AMNI_RAY_MEM_REP','1.0')),**({'dlock':True} if os.environ.get('AMNI_RAY_MEM_DLOCK','0')=='1' else {})} if getattr(e,'impl','')=='rust' else {}));return
    if ch:yield _rchat(message,mem['hist'],user,session,e) or "I'm not sure about that one yet.";return
    rk,fq=_rknow(message) if os.environ.get('AMNI_RAY_RKNOW','1')=='1' and (fg or not PERSONAL.search(message)) else (None,False)
    if rk:yield rk['reply'];return
    fg=fg or (gd and fq)
    rc=_rchat(message,mem['hist'],user,session,e,'first') if not fg and os.environ.get('AMNI_RCHAT','1')=='1' and os.environ.get('AMNI_RCHAT_FIRST','1')=='1' else None
    if rc:yield rc;return
    h=None if fg else _ray_guide(e,message);g=h[3] if h else None;src=f" (Source: {_cite(h[5])})" if h and len(h)>5 and h[5] else ''
    if g is None and not fg:
        lr=_ray_learned(message)
        if lr:yield (f"{lr['span']}. " if lr.get('span') else '')+f"{lr['a']} (I learned this earlier from {_cite(lr.get('title'),lr.get('src') or '') if lr.get('local') else lr.get('title') or 'the web'}.)";return
    if g is None and not fg and os.environ.get('AMNI_RAY_LEARN','1')=='1' and not PERSONAL.search(message):
        _learned[0]=_learned[0] or Learned();r=learn(message,_learned[0])
        if r:yield (f"{r['span']}. " if r.get('span') else '')+f"{r['a']} (Source: {_cite(r.get('title'),r.get('src') or '') if r.get('local') else r.get('title') or 'Wikipedia'}. I'll remember this.)";return
    rc=_rchat(message,mem['hist'],user,session,e) if g is None and os.environ.get('AMNI_RCHAT','1')=='1' and not fg else None
    if rc:yield rc;return
    if g is None and os.environ.get('AMNI_RAY_QA_DECLINE','1')=='1':yield "I'm not sure about that one yet.";return
    yield from e.stream(prompt,guide=(b' '+g) if g else None,beta=float(os.environ.get('AMNI_RAY_BETA','20')),max_bytes=max(16,min(max(int(max_new_tokens),900),int(os.environ.get('AMNI_RAY_MAX_BYTES','900')))),temp=float(os.environ.get('AMNI_RAY_TEMP','0.7')) if do_sample else 0.35,topk=int(os.environ.get('AMNI_RAY_TOPK','12')),stop=('\n\n','\nUser:','\nAdam:'))
    if src:yield src
def chat(message:str,system:str='',history=None,facts=None,max_new_tokens:int=512,do_sample:bool=True,user=None,session=None)->Dict:
    em=_em_respond(message)
    if em:return {'answer':em,'tier':'tier_'+(_em_detect(message) or {}).get('tier','emergency'),'tokens':len(em.encode('utf-8'))}
    r=_chat(message,system,history,facts,max_new_tokens,do_sample,user,session);r['answer']=_em_guard(message,r.get('answer') or '');return r
def _chat(message:str,system:str='',history=None,facts=None,max_new_tokens:int=512,do_sample:bool=True,user=None,session=None)->Dict:
    at=_at.answer(message,history,max_new_tokens,user,session)
    if at:return {'answer':at,'tier':'tier_adam_t','tokens':len(at.encode('utf-8'))}
    if backend_name()=='ray':
        t=''.join(_ray_stream(message,history,max_new_tokens,do_sample,user,session));return {'answer':t.strip(),'tier':'tier_ray','tokens':len(t.encode('utf-8'))}
    url=server_url()+'/v1/chat/completions'
    body={
        'model':model_id(),
        'messages':_messages(system,message,history,facts),
        'max_tokens':int(max_new_tokens),
        'temperature':0.7 if do_sample else 0.0,
        'top_p':0.8,
        'chat_template_kwargs':{'enable_thinking':False},
    }
    r=_post(url,body)
    choice=(r.get('choices') or [{}])[0]
    ans=((choice.get('message') or {}).get('content') or '').strip()
    usage=r.get('usage') or {}
    return {'answer':ans,'tier':'tier_gguf','tokens':int(usage.get('completion_tokens') or 0),'raw':r}
def chat_stream(message:str,system:str='',history=None,facts=None,max_new_tokens:int=512,do_sample:bool=True,user=None,session=None)->Iterator[str]:
    em=_em_respond(message)
    if em:yield em;return
    yield from _em_stream(message,_chat_stream(message,system,history,facts,max_new_tokens,do_sample,user,session))
def _chat_stream(message:str,system:str='',history=None,facts=None,max_new_tokens:int=512,do_sample:bool=True,user=None,session=None)->Iterator[str]:
    at=_at.answer(message,history,max_new_tokens,user,session)
    if at:yield at;return
    if backend_name()=='ray':
        yield from _ray_stream(message,history,max_new_tokens,do_sample,user,session);return
    url=server_url()+'/v1/chat/completions'
    body={
        'model':model_id(),
        'messages':_messages(system,message,history,facts),
        'max_tokens':int(max_new_tokens),
        'temperature':0.7 if do_sample else 0.0,
        'stream':True,
        'chat_template_kwargs':{'enable_thinking':False},
    }
    data=json.dumps(body).encode('utf-8')
    req=urllib.request.Request(url,data=data,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=300) as resp:
        buf=b''
        while True:
            chunk=resp.read(256)
            if not chunk:break
            buf+=chunk
            while b'\n' in buf:
                line,buf=buf.split(b'\n',1)
                s=line.decode('utf-8','ignore').strip()
                if not s.startswith('data:'):continue
                payload=s[5:].strip()
                if payload=='[DONE]':return
                try:obj=json.loads(payload)
                except Exception:continue
                delta=((obj.get('choices') or [{}])[0].get('delta') or {})
                t=delta.get('content') or ''
                if t:yield t
def ollama_modelfile(gguf_path:str,name:str='qwen38-27b-aggressive')->str:
    return f'FROM {gguf_path}\nPARAMETER temperature 0.7\nPARAMETER top_p 0.8\nPARAMETER top_k 20\nPARAMETER num_ctx 8192\n'
def activate(gguf_path:str,backend:str='gguf',model:str='qwen38-27b-aggressive',persist:bool=True)->Dict:
    os.environ['AMNI_GEN_BACKEND']=backend
    if backend=='ray':os.environ['AMNI_RAY_PACK']=gguf_path;os.environ['AMNI_RAY_MODEL']=model
    os.environ['AMNI_GGUF_MODEL']=model
    os.environ['AMNI_ACTIVE_GGUF']=gguf_path
    if persist:
        try:
            from amni.bootstrap import load_config,save_config
            cfg=load_config();cfg['gen_backend']=backend;cfg['active_ray' if backend=='ray' else 'active_gguf']=gguf_path;save_config(cfg)
        except Exception as e:
            return {'ok':True,'persisted':False,'error':str(e)[:160],'backend':backend,'model':model,'path':gguf_path}
    return {'ok':True,'persisted':bool(persist),'backend':backend,'model':model,'path':gguf_path}
class Svc:
    def chat(self,user_msg:str,system=None,history=None,facts=None,max_new_tokens:int=80,do_sample:bool=False,**kw)->Tuple[str,int]:
        r=chat(user_msg,system=system or '',history=history,facts=facts,max_new_tokens=max_new_tokens,do_sample=do_sample);return (r.get('answer') or ''),int(r.get('tokens') or 0)
    def chat_stream(self,user_msg:str,system=None,history=None,facts=None,max_new_tokens:int=80,do_sample:bool=False,**kw)->Iterator[str]:
        yield from chat_stream(user_msg,system=system or '',history=history,facts=facts,max_new_tokens=max_new_tokens,do_sample=do_sample)
def svc()->Optional[Svc]:
    return Svc() if enabled() else None
