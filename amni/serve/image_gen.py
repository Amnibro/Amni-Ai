import os,re,threading,time
from pathlib import Path
from amni.serve import ami_bans,amni_gen_client,gen_safety,haven_policy,output_scan
CTX=threading.local();LAST=threading.local()
_FAKE=re.compile(r'!\[[^\]]*\]\([^)]*\)|<(?:img|image)\b[^>]*>|https?://(?:i\.)?imgur\.com/\S+|https?://[^\s<>)\]]+\.(?:png|jpe?g|gif|webp)(?:\?[^\s<>)\]]*)?|/(?:uploads/)(?:[\w-]+/)?[\w.-]+\.(?:png|jpe?g|gif|webp)',re.I)
def _uid(user_id:str='')->str:return str(user_id or getattr(CTX,'user_id','') or '')
def _who(user:str='')->str:return str(user or getattr(CTX,'user','') or '')
def _haven(haven=None):return haven if haven is not None else getattr(CTX,'haven',None)
def clean(text:str)->str:
    t=_FAKE.sub('',text or '');t=re.sub(r'[ \t]+\n','\n',t);t=re.sub(r'\n{3,}','\n\n',t)
    return t.strip()
def run(prompt:str,user_id:str='',user:str='',haven=None,as_image:bool=True,generate=None,scan=None,classify=None)->str:
    LAST.png=None;LAST.url='';LAST.msg=''
    def done(s):
        LAST.msg=s;return s
    d=(classify or gen_safety.classify)(prompt,as_image=as_image);uid=_uid(user_id);who=_who(user)
    if d.get('action')=='ban':
        if uid:ami_bans.ban(uid,d.get('reason') or 'minor',prompt,who)
        return done(gen_safety.reply_for(d))
    if d.get('action')=='refuse':return done(gen_safety.reply_for(d))
    if haven_policy.face_request(prompt):return done(haven_policy.REFUSE_FACE)
    try:png=(generate or amni_gen_client.generate)(prompt)
    except TimeoutError as e:return done(haven_policy.offline_msg(e))
    except Exception as e:return done(haven_policy.offline_msg(e))
    sc=(scan or output_scan.scan)(png)
    if sc.get('action')=='ban':
        if uid:ami_bans.ban(uid,sc.get('reason') or 'minor',prompt,who)
        return done(gen_safety.REFUSE_BAN)
    if not sc.get('ok'):return done(gen_safety.reply_for(sc))
    LAST.png=png;out=Path(os.environ.get('AMI_DATA',os.path.expanduser('~/.local/share/ami')))/'outputs';out.mkdir(parents=True,exist_ok=True)
    p=out/f'ami-{int(time.time()*1000)}.png';p.write_bytes(png);LAST.url=str(p)
    return done(f'Generated a SFW image. It will be attached to the reply. Write a short caption and do not invent an /uploads path. Local path: {p}')
def finish(text:str,question:str,force:bool=False)->str:
    a=clean(text)
    if not gen_safety.wants_image(question or ''):return a
    if getattr(LAST,'png',None):return a or 'Here you go.'
    msg=getattr(LAST,'msg','') or ''
    if force and not msg:
        msg=run(question);a=clean(a)
        if getattr(LAST,'png',None):return a or 'Here you go.'
    out=(msg or a or 'the image GPU is busy; try again later').strip()
    return haven_policy.offline_msg(out) if re.search(r'(?i)Image generation failed:|HTTPError|HTTP Error \d+',out) else out
def should_reply(user_id:str)->bool:return not ami_bans.blocked(str(user_id or ''))
def attach_post(h,ch:str,text:str,reply_to=None,png=None):
    t=(text or '').strip() or ('Here you go.' if png else '')
    if not t and not png:return None
    return h.post(ch,t,reply_to,image=png)
