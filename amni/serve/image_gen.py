import os,re,tempfile,threading,time
from pathlib import Path
from amni.serve import ami_bans,amni_gen_client,gen_safety,haven_policy,output_scan
CTX=threading.local();LAST=threading.local()
TMP_PREFIX='ami-img-'
_FAKE=re.compile(r'!\[[^\]]*\]\([^)]*\)|<(?:img|image)\b[^>]*>|https?://(?:i\.)?imgur\.com/\S+|https?://[^\s<>)\]]+\.(?:png|jpe?g|gif|webp)(?:\?[^\s<>)\]]*)?|/(?:uploads/)(?:[\w-]+/)?[\w.-]+\.(?:png|jpe?g|gif|webp)',re.I)
OK='Generated a SFW image. It will be attached to the reply. Write a short caption and do not invent an /uploads path.'
def _uid(user_id:str='')->str:return str(user_id or getattr(CTX,'user_id','') or '')
def _who(user:str='')->str:return str(user or getattr(CTX,'user','') or '')
def _ch()->str:return str(getattr(CTX,'channel','') or '')
def _mid():return getattr(CTX,'message_id',None)
def tmp_dir()->Path:
    d=Path(os.environ.get('AMI_IMG_TMP') or tempfile.gettempdir());d.mkdir(parents=True,exist_ok=True);return d
def drop(p=None)->None:
    path=Path(p or getattr(LAST,'path','') or '')
    if path and path.is_file() and path.name.startswith(TMP_PREFIX):
        try:path.unlink()
        except OSError:pass
    if not p or str(getattr(LAST,'path',''))==str(path):
        try:LAST.path=''
        except Exception:pass
def stash(png:bytes)->Path:
    fd,name=tempfile.mkstemp(prefix=TMP_PREFIX,suffix='.png',dir=str(tmp_dir()));os.close(fd);p=Path(name)
    try:
        p.write_bytes(png);os.chmod(p,0o600);LAST.path=str(p);LAST.png=png;return p
    except Exception:
        drop(p);raise
def sweep(max_age:float=3600)->int:
    n,now,cut=0,time.time(),float(max_age)
    for f in tmp_dir().glob(TMP_PREFIX+'*'):
        try:
            if f.is_file() and now-f.stat().st_mtime>=cut:f.unlink();n+=1
        except OSError:pass
    return n
def reset()->None:
    drop();LAST.png=None;LAST.url='';LAST.msg='';LAST.edit='';LAST.path='';CTX.init=None
def clean(text:str)->str:
    t=_FAKE.sub('',text or '');t=re.sub(r'[ \t]+\n','\n',t);t=re.sub(r'\n{3,}','\n\n',t)
    return haven_policy.sanitize_out(t)
def pull_init(m=None,ctx=None)->bytes|None:
    raw=getattr(CTX,'init',None)
    if raw:return raw if isinstance(raw,bytes) and raw else None
    try:
        from amni.serve.haven_ami import image_urls
        from amni.serve import server_tools as st
    except Exception:
        return None
    urls=image_urls(m or {})
    rc=(m or {}).get('replyContext') if isinstance(m,dict) else None
    if not urls and isinstance(rc,dict):urls=image_urls(rc)
    for u in urls or []:
        try:
            for c in st._image_candidates(u):
                try:b,ct=st._get_image(c)
                except Exception:continue
                if st._img_kind(b,ct):return b
        except Exception:continue
    return None
def _call(fn,prompt:str,neg:str,init):
    try:return fn(prompt,negative=neg,init=init)
    except TypeError:
        try:return fn(prompt)
        except TypeError:return fn(prompt,neg)
def _ban(uid,reason,prompt,who,att=None):
    if not uid:return
    ami_bans.ban(uid,reason,prompt,who,channel=_ch(),message_id=_mid(),attachment=att)
def run(prompt:str,user_id:str='',user:str='',haven=None,as_image:bool=True,generate=None,scan=None,classify=None,init=None)->str:
    LAST.png=None;LAST.url='';LAST.msg='';LAST.edit='';drop()
    def done(s):
        LAST.msg=s;return s
    d=(classify or gen_safety.classify)(prompt,as_image=as_image);uid=_uid(user_id);who=_who(user)
    raw=init if init is not None else pull_init()
    if d.get('action')=='ban':
        _ban(uid,d.get('reason') or 'minor',prompt,who,raw)
        return done(gen_safety.reply_for(d))
    if d.get('action')=='refuse':return done(gen_safety.reply_for(d))
    if haven_policy.face_request(prompt):return done(haven_policy.REFUSE_FACE)
    fn=generate or amni_gen_client.generate;neg=haven_policy.SAFE_NEG
    cap=''
    if raw and fn is amni_gen_client.generate:
        try:
            from amni.serve.server_tools import vl_read,_img_kind
            cap=vl_read(raw,_img_kind(raw) or 'image/png','Describe this image literally: exact shapes (including how many sides), colors, letters, layout and objects. Do not invent anything that is not visible.')
        except Exception:cap=''
    if raw:
        keep='Edit the existing image. Keep the same composition, shapes, number of sides, letters and layout. Do not add new objects or change geometry.'
        prompt2=haven_policy.prepare_prompt(keep+' User request: '+haven_policy.tame(prompt).strip()+((' Existing image: '+cap) if cap else ''))
    else:
        prompt2=haven_policy.prepare_prompt(prompt)
    try:png=_call(fn,prompt2,neg,raw)
    except Exception as e:
        if not raw:return done(haven_policy.offline_msg(e))
        try:
            png=_call(fn,prompt2,neg,None);LAST.edit='vision'
        except Exception as e2:return done(haven_policy.offline_msg(e2))
    else:
        LAST.edit=('edit' if raw else 'txt') if png else ''
    if not png:return done(haven_policy.OFFLINE)
    sc=(scan or output_scan.scan)(png)
    if sc.get('action')=='ban':
        _ban(uid,sc.get('reason') or 'minor',prompt,who,raw)
        return done(gen_safety.REFUSE_BAN)
    if not sc.get('ok'):return done(gen_safety.reply_for(sc))
    stash(png);LAST.url=''
    return done(OK)
def _said(a:str)->str:
    note=' I used a description of your image as guidance, because direct image-edit was not available.' if getattr(LAST,'edit','')=='vision' else ''
    return (a or 'Here you go.')+note
def finish(text:str,question:str,force:bool=False)->str:
    png=getattr(LAST,'png',None);a=haven_policy.caption(clean(text),bool(png))
    if not (gen_safety.wants_image(question or '') or getattr(CTX,'follow',False)):return a
    if png:return _said(a)
    if force:
        LAST.msg='';msg=run(question);a=haven_policy.caption(a,bool(getattr(LAST,'png',None)))
        if getattr(LAST,'png',None):return _said(a)
        out=(msg or a or haven_policy.OFFLINE).strip()
        return haven_policy.offline_msg(out) if re.search(r'(?i)Image generation failed:|HTTPError|HTTP Error \d+',out) else haven_policy.caption(out) or out
    out=(getattr(LAST,'msg','') or a or haven_policy.OFFLINE).strip()
    return haven_policy.offline_msg(out) if re.search(r'(?i)Image generation failed:|HTTPError|HTTP Error \d+',out) else haven_policy.caption(out) or out
def should_reply(user_id:str)->bool:return not ami_bans.blocked(str(user_id or ''))
def attach_post(h,ch:str,text:str,reply_to=None,png=None):
    t=haven_policy.caption((text or '').strip(),bool(png or getattr(LAST,'png',None))) or ('Here you go.' if (png or getattr(LAST,'png',None)) else '')
    if not t and not png and not getattr(LAST,'png',None):return None
    try:return h.post(ch,t,reply_to,image=png if png is not None else getattr(LAST,'png',None))
    finally:drop()
