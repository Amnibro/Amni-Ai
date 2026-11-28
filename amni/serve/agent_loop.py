import json,os,re,time
import requests
from amni.serve import agentic as _ag
STEPS=7
def tool(name:str,desc:str,props:dict,req:list,fn)->dict:return {'name':name,'desc':desc,'props':props,'req':req,'fn':fn}
def schema(tools:list)->dict:
    one=lambda t:{'type':'object','properties':{'check':{'type':'string','maxLength':177},'plan':{'type':'string','maxLength':177},'tool':{'const':t['name']},'args':{'type':'object','properties':t['props'],'required':t['req']}},'required':['check','plan','tool','args']}
    return {'anyOf':[one(t) for t in tools]+[one(tool('final','',{'text':{'type':'string','maxLength':777}},['text'],None))]}
def validate(tools:list,step)->tuple:
    if not isinstance(step,dict):return '',{},'Reply with one JSON step.'
    n=str(step.get('tool') or ('final' if 'final' in step else ''));a=step.get('args') if isinstance(step.get('args'),dict) else ({'text':step['final']} if 'final' in step else {})
    t=next((x for x in tools if x['name']==n),None) or (tool('final','',{'text':{'type':'string'}},['text'],None) if n=='final' else None)
    if t is None:return n,a,f'There is no tool named {n!r}. Use only: '+', '.join(x['name'] for x in tools)+', final.'
    miss=[k for k in t['req'] if a.get(k) in (None,'')]
    if miss:return n,a,f'{n} needs '+', '.join(miss)+'.'
    out={}
    for k,v in a.items():
        p=t['props'].get(k)
        if p is None:continue
        try:out[k]=int(v) if p.get('type')=='integer' else str(v)
        except Exception:return n,a,f'{n}.{k} must be an integer.'
        if p.get('type')=='integer' and not (p.get('minimum',-10**12)<=out[k]<=p.get('maximum',10**12)):return n,a,f"{n}.{k} must be between {p.get('minimum')} and {p.get('maximum')}."
    return n,out,''
def tokens(msgs:list)->int:return int(sum(len(str(m.get('content') or '')) for m in msgs)/3.5)+7*len(msgs)
def compact(msgs:list,limit:int,keep:int=4)->tuple:
    if tokens(msgs)<=limit or len(msgs)<=keep+2:return msgs,''
    old=msgs[2:-keep];prev=next((m['content'] for m in old if str(m.get('content','')).startswith('WORKING MEMORY')),'')
    done=[re.sub(r'\s+',' ',str(m.get('content') or ''))[:177] for m in old if m.get('role')=='user' and str(m.get('content','')).startswith('OBSERVATION')]
    s=('WORKING MEMORY (compacted): '+(prev[29:]+' | ' if prev else '')+' | '.join(done))[-1777:]
    return [msgs[0],msgs[1],{'role':'user','content':s},*msgs[-keep:]],s
def llama(url:str=''):
    u=(url or os.environ.get('AMNI_GGUF_URL') or 'http://127.0.0.1:8807').rstrip('/')
    def chat(msgs,sch=None,mx=277,think=False,temp=0.2,top_p=0.8):
        r=requests.post(u+'/v1/chat/completions',json={'messages':msgs,'max_tokens':mx,'temperature':temp,'top_p':top_p,'chat_template_kwargs':{'enable_thinking':think},**({'response_format':{'type':'json_schema','json_schema':{'schema':sch}}} if sch else {})},timeout=277);r.raise_for_status()
        m=(r.json().get('choices') or [{}])[0].get('message') or {}
        return ((m.get('reasoning_content') or '')+'\n'+(m.get('content') or '')).strip() if think else m.get('content') or ''
    return chat
def n_ctx(url:str='',d:int=7168)->int:
    try:return int(requests.get((url or os.environ.get('AMNI_GGUF_URL') or 'http://127.0.0.1:8807').rstrip('/')+'/props',timeout=3).json()['default_generation_settings']['n_ctx'])
    except Exception:return d
def run(goal:str,tools:list,chat=None,system:str='',pinned=lambda:'',verify=lambda t,obs:'',steps:int=STEPS,ctx:int=7168,need_tool:bool=True,summary:str='',max_calls:int=0)->dict:
    chat=chat or llama();sch=schema(tools);t0=time.time()
    lines='\n'.join(f"- {t['name']}({', '.join(k+('*' if k in t['req'] else '') for k in t['props'])}): {t['desc']}" for t in tools)
    sysm=lambda:{'role':'system','content':(system+'\n\n' if system else '')+'You act step by step with real tools. Each step is ONE JSON object: check (did the last observation meet the goal, and what it means), plan (the next move and why), tool, args. Use only the tools listed. Never invent tools, commands or results. Give final only after a real observation answers the goal, and say it in your own words.\nTools:\n'+lines+'\n- final(text*): your reply to the user.'+(f'\n\nPINNED STATE (always true, keep it):\n{pinned()}' if pinned() else '')}
    msgs=[sysm(),{'role':'user','content':'GOAL: '+goal+(f'\n\nEARLIER IN THIS CHANNEL: {summary}' if summary else '')}];trace=[];obs=[];mem='';rej=0;last=None
    for i in range(steps):
        msgs[0]=sysm();msgs,m2=compact(msgs,int(ctx*0.7)-277);mem=m2 or mem;s0=time.time()
        try:raw=chat(msgs,sch)
        except Exception as e:trace.append({'tool':'(error)','args':{},'out':f'{type(e).__name__}: {str(e)[:177]}','ms':int((time.time()-s0)*1000)});break
        st=_ag._parse_step(raw);n,a,err=validate(tools,st);ms=int((time.time()-s0)*1000)
        if not err and n=='final':
            bad='You must run a tool and observe its real output before the final answer.' if need_tool and not obs else verify(a.get('text',''),obs)
            if not bad:trace.append({'tool':'final','args':a,'ms':ms,'check':(st or {}).get('check',''),'plan':(st or {}).get('plan','')});return {'answer':a['text'],'trace':trace,'obs':obs,'memory':mem,'steps':i+1,'ms':int((time.time()-t0)*1000)}
            err=bad;rej+=1
        sig=(n,json.dumps(a,sort_keys=True))
        if not err and sig==last and n!='final':err=f'You just ran {n} with the same args. Use that result or do something different.'
        if not err and max_calls and n!='final' and len([o for o in obs if not str(o['tool']).endswith('help')])>=max_calls:err=f'You already used your {max_calls} tool call. Check the result answers the request, then give final.'
        out=err or ''
        if not err:
            try:out=str(next(x for x in tools if x['name']==n)['fn'](**a))
            except Exception as e:out=f'{n} failed: {type(e).__name__}: {str(e)[:177]}'
            obs.append({'tool':n,'args':a,'out':out});last=sig
        rej+=bool(err) and n!='final'
        trace.append({'tool':n or '(invalid)','args':a,'out':out[:777],'ms':ms,'rejected':bool(err),'check':(st or {}).get('check',''),'plan':(st or {}).get('plan','')})
        msgs+=[{'role':'assistant','content':raw[:1777]},{'role':'user','content':('REJECTED: '+err if err else f'OBSERVATION from {n} (real tool output):\n{out[:2777]}')+f'\nStep {i+1}/{steps}. Next JSON step.'}]
        if rej>=3 or len(obs)>=3 and len({o['out'] for o in obs[-3:]})==1 and _ag._stalled([{'tool':x['tool'],'args':x['args'],'result':x.get('out','')} for x in trace]):break
    return {'answer':'','trace':trace,'obs':obs,'memory':mem,'steps':len(trace),'ms':int((time.time()-t0)*1000)}
