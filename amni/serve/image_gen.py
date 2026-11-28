import os,threading,time
from pathlib import Path
from amni.serve import ami_bans,amni_gen_client,gen_safety,output_scan
CTX=threading.local();LAST=threading.local()
def _uid(user_id:str='')->str:return str(user_id or getattr(CTX,'user_id','') or '')
def _who(user:str='')->str:return str(user or getattr(CTX,'user','') or '')
def _haven(haven=None):return haven if haven is not None else getattr(CTX,'haven',None)
def run(prompt:str,user_id:str='',user:str='',haven=None,as_image:bool=True,generate=None,scan=None,classify=None)->str:
    LAST.png=None;LAST.url=''
    d=(classify or gen_safety.classify)(prompt,as_image=as_image);uid=_uid(user_id);who=_who(user)
    if d.get('action')=='ban':
        if uid:ami_bans.ban(uid,d.get('reason') or 'minor',prompt,who)
        return gen_safety.reply_for(d)
    if d.get('action')=='refuse':return gen_safety.reply_for(d)
    try:png=(generate or amni_gen_client.generate)(prompt)
    except TimeoutError as e:return str(e)
    except Exception as e:return f'Image generation failed: {type(e).__name__}: {str(e)[:200]}'
    sc=(scan or output_scan.scan)(png)
    if sc.get('action')=='ban':
        if uid:ami_bans.ban(uid,sc.get('reason') or 'minor',prompt,who)
        return gen_safety.REFUSE_BAN
    if not sc.get('ok'):return gen_safety.reply_for(sc)
    LAST.png=png;out=Path(os.environ.get('AMI_DATA',os.path.expanduser('~/.local/share/ami')))/'outputs';out.mkdir(parents=True,exist_ok=True)
    p=out/f'ami-{int(time.time()*1000)}.png';p.write_bytes(png);LAST.url=str(p)
    return f'Generated a SFW image. It will be attached to the reply. Write a short caption and do not invent an /uploads path. Local path: {p}'
def should_reply(user_id:str)->bool:return not ami_bans.blocked(str(user_id or ''))
def attach_post(h,ch:str,text:str,reply_to=None,png=None):
    t=(text or '').strip() or ('Here you go.' if png else '')
    if not t and not png:return None
    return h.post(ch,t,reply_to,image=png)
