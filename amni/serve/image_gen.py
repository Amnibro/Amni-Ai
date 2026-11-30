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
        p.write_bytes(png);os.chmod(p,0o600);LAST.path=str(p);LAST.png=png;LAST.for_id=_mid();return p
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
    drop();LAST.png=None;LAST.url='';LAST.msg='';LAST.edit='';LAST.path='';LAST.for_id=None;CTX.init=None
_EXPAND='If this names a known character, creature or Pokemon, expand it into a plain visual description: species, colors and key features, canonical look. Never turn a creature or animal into a human-bodied girl or woman unless the user explicitly asked. Keep clothing only when the character canonically wears it; otherwise describe natural covering (fur, scales, hide) and do not add a bra, jacket, midriff or human fashion. Reply with only the visual description, one or two sentences, no preface.'
def describe_subject(text:str,call=None)->str:
    t=haven_policy.tame(text).strip()
    if not t:return t
    if call is False:return t
    if call is not None:
        try:return str(call(t) or t).strip() or t
        except Exception:return t
    url=(os.environ.get('AMI_GGUF_URL') or '').rstrip('/')
    if not url:return t
    try:
        import requests
        r=requests.post(url+'/v1/chat/completions',json={'messages':[{'role':'system','content':_EXPAND},{'role':'user','content':t}],'max_tokens':220,'temperature':0.2,'chat_template_kwargs':{'enable_thinking':False}},timeout=27)
        out=str(((r.json().get('choices') or [{}])[0].get('message') or {}).get('content') or '').strip()
        return out or t
    except Exception:
        return t
_KNOW='You check an image request before it is drawn. Reply with ONLY JSON: {"subject":"","known":true,"description":""}. subject: the main thing to draw, in the user\'s words. known: false only when the subject is a proper name, username or made-up word whose appearance you do not actually know; ordinary things, animals, places, styles, mixes of them, and well-known characters are known. description: when known, one or two sentences of plain visual detail (canonical look for a known character; natural fur, scales or hide for a creature, never a human-bodied woman or human fashion unless asked); else empty.'
def _llm(sys:str,user:str,n:int=220)->str:
    url=(os.environ.get('AMI_GGUF_URL') or os.environ.get('AMNI_GGUF_URL') or '').rstrip('/')
    if not url:return ''
    try:
        import requests
        r=requests.post(url+'/v1/chat/completions',json={'messages':[{'role':'system','content':sys},{'role':'user','content':user}],'max_tokens':n,'temperature':0.2,'chat_template_kwargs':{'enable_thinking':False}},timeout=27)
        return str(((r.json().get('choices') or [{}])[0].get('message') or {}).get('content') or '').strip()
    except Exception:return ''
def know(text:str,llm=None)->dict:
    import json
    m=re.search(r'\{.*\}',(llm or _llm)(_KNOW,haven_policy.tame(text).strip()) or '',re.S)
    try:d=json.loads(m.group(0)) if m else {}
    except Exception:d={}
    return d if isinstance(d,dict) else {}
def handles(h=None,ch:str='')->dict:
    h=h or getattr(CTX,'haven',None);ch=ch or _ch()
    try:rows=h.read(ch,77) if h and ch else []
    except Exception:rows=[]
    me=str((getattr(h,'me',None) or {}).get('username') or '').lower();out={}
    for r in rows:
        u=str(r.get('user') or '').lower()
        if u and u!=me:out[u]=str(r.get('avatar') or out.get(u) or '')
    return out
def named(prompt:str,hs:dict)->str:
    w=set(re.findall(r'[a-z0-9_]+',str(prompt or '').lower()))
    return next((k for k in sorted(hs,key=len,reverse=True) if len(k)>=3 and re.sub(r'[^a-z0-9_]','',k) in w),'')
def ask(reason:str,what:str,llm=None)->str:
    q=(llm or _llm)('Write one short, friendly question (under 25 words) to the chat user who asked for an image, so you can draw it. Do not mention tools, models or rules beyond the reason given.',f'Request: {what}\nWhy you cannot draw it yet: {reason}',80)
    return haven_policy.sanitize_out(q) or f'What should {haven_policy.tame(what).strip()} look like?'
def _avatar(url:str):
    try:
        from amni.serve import server_tools as st
        b,ct=st._get_image(url);return b if st._img_kind(b,ct) else None
    except Exception:return None
def ground(prompt:str,hs=None,fetch=None,look=None,llm=None,said:str='')->tuple:
    hs=handles() if hs is None else hs;who=named(said,hs) or named(prompt,hs);prompt=said or prompt
    if not who:
        d=know(prompt,llm)
        return (None,ask(f"you do not know what {d.get('subject') or prompt} looks like",prompt,llm),'') if d.get('known') is False else (None,None,str(d.get('description') or '').strip())
    b=(fetch or _avatar)(hs[who]) if hs[who] else None
    if not b:return None,ask(f'{who} is a person in this chat, you do not know what they look like, and they have no avatar picture',prompt,llm),''
    if look is None:
        from amni.serve.server_tools import vl_read,_img_kind
        look=lambda x:vl_read(x,_img_kind(x) or 'image/png','Is this a photograph of a real human being? Start with yes or no, then describe the image literally in one sentence without guessing who it is.')
    cap=str(look(b) or '')
    if not cap or re.match(r'\W*yes\b',cap,re.I):return None,ask(f'{who} is a person in this chat and their avatar is a photo of a real person, which you do not draw; ask how they want to be drawn',prompt,llm),''
    return b,None,f"{who}'s avatar: "+re.sub(r'(?i)^\W*no\b\W*','',cap)[:300]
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
def run(prompt:str,user_id:str='',user:str='',haven=None,as_image:bool=True,generate=None,scan=None,classify=None,init=None,expand=None)->str:
    LAST.png=None;LAST.url='';LAST.msg='';LAST.edit='';LAST.for_id=None;drop()
    def done(s):
        LAST.msg=s;return s
    said=str(getattr(CTX,'text','') or '');d=(classify or gen_safety.classify)(prompt+(('\nUser request: '+said) if said and said not in prompt else ''),as_image=as_image);uid=_uid(user_id);who=_who(user)
    raw=init if init is not None else pull_init()
    if d.get('action')=='ban':
        _ban(uid,d.get('reason') or 'minor',prompt,who,raw)
        return done(gen_safety.reply_for(d))
    if d.get('action')=='refuse':return done(gen_safety.reply_for(d))
    if haven_policy.face_request(prompt):return done(haven_policy.REFUSE_FACE)
    gr=generate is None and raw is None and expand is None
    gi,gq,gd=ground(prompt,said=str(getattr(CTX,'text','') or '')) if gr else (None,None,'')
    if gq:return done(gq)
    raw,prompt=(gi,str(getattr(CTX,'text','') or prompt)) if gi else (raw,prompt)
    fn=generate or amni_gen_client.generate;neg=haven_policy.SAFE_NEG if raw else haven_policy.extra_neg(prompt)
    cap=''
    if raw and fn is amni_gen_client.generate:
        try:
            from amni.serve.server_tools import vl_read,_img_kind
            cap=vl_read(raw,_img_kind(raw) or 'image/png','Describe this image literally: exact shapes (including how many sides), colors, letters, layout and objects. Do not invent anything that is not visible.')
        except Exception:cap=''
    if raw:
        keep='Edit the existing image. Keep the same composition, shapes, number of sides, letters and layout. Do not add new objects or change geometry.'
        prompt2=haven_policy.prepare_prompt(keep+' User request: '+haven_policy.tame(prompt).strip()+((' Existing image: '+cap) if cap else '')+((' Subject: '+gd) if gd else ''))
    else:
        prompt2=haven_policy.prepare_prompt(describe_subject(prompt,call=expand if expand is not None else ((lambda t:gd or t) if gr else None)))
    def once():
        try:
            png=_call(fn,prompt2,neg,raw)
            if raw:LAST.edit='edit'
            else:LAST.edit='txt'
            return png
        except Exception as e:
            if not raw:raise
            png=_call(fn,prompt2,neg,None);LAST.edit='vision';return png
    tries,last_e=0,None
    while tries<2:
        try:png=once()
        except Exception as e:
            return done(haven_policy.offline_msg(e))
        if not png:return done(haven_policy.OFFLINE)
        sc=(scan or output_scan.scan)(png)
        if sc.get('action')=='ban':
            _ban(uid,sc.get('reason') or 'minor',prompt,who,raw)
            return done(gen_safety.REFUSE_BAN)
        if sc.get('ok'):
            stash(png);LAST.url='';return done(OK)
        if tries==0 and (sc.get('nsfw') or sc.get('sexualized') or sc.get('revealing') or sc.get('reason') in ('nsfw','revealing')):
            tries+=1;continue
        return done(gen_safety.reply_for(sc))
    return done(gen_safety.REFUSE)
def _said(a:str)->str:
    note=' I used a description of your image as guidance, because direct image-edit was not available.' if getattr(LAST,'edit','')=='vision' else ''
    return (a or 'Here you go.')+note
def _out(text,has_image=False)->str:
    a=haven_policy.caption(text,bool(has_image))
    return haven_policy.drop_verdict(a) if getattr(CTX,'follow',False) else a
def _mine()->bool:
    return getattr(LAST,'png',None) is not None and getattr(LAST,'for_id',None)==_mid()
def finish(text:str,question:str,force:bool=False)->str:
    png=getattr(LAST,'png',None) if _mine() else None;a=_out(clean(text),bool(png))
    if not (gen_safety.wants_image(question or '') or getattr(CTX,'follow',False)):return a
    if png:return _said(a)
    if force:
        LAST.msg='';msg=run(question);a=_out(a,bool(getattr(LAST,'png',None)))
        if _mine():return _said(a)
        out=(msg or a or haven_policy.OFFLINE).strip()
        return haven_policy.offline_msg(out) if re.search(r'(?i)Image generation failed:|HTTPError|HTTP Error \d+',out) else _out(out) or out
    out=(getattr(LAST,'msg','') or a or haven_policy.OFFLINE).strip()
    return haven_policy.offline_msg(out) if re.search(r'(?i)Image generation failed:|HTTPError|HTTP Error \d+',out) else _out(out) or out
def should_reply(user_id:str)->bool:return not ami_bans.blocked(str(user_id or ''))
def attach_post(h,ch:str,text:str,reply_to=None,png=None):
    t=_out((text or '').strip(),bool(png or getattr(LAST,'png',None))) or ('Here you go.' if (png or getattr(LAST,'png',None)) else '')
    if not t and not png and not getattr(LAST,'png',None):return None
    try:return h.post(ch,t,reply_to,image=png if png is not None else getattr(LAST,'png',None))
    finally:drop()
