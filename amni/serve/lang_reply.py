import re
NAMES={'chinese':'zh','mandarin':'zh','zhongwen':'zh','japanese':'ja','nihongo':'ja','korean':'ko','russian':'ru','norwegian':'no','norsk':'no','spanish':'es','espanol':'es','español':'es','french':'fr','francais':'fr','français':'fr','german':'de','deutsch':'de','italian':'it','portuguese':'pt','dutch':'nl','swedish':'sv','danish':'da','finnish':'fi','polish':'pl','ukrainian':'uk','arabic':'ar','hebrew':'he','hindi':'hi','thai':'th','vietnamese':'vi'}
LABEL={'zh':'Chinese (Mandarin)','ja':'Japanese','ko':'Korean','ru':'Russian','no':'Norwegian','es':'Spanish','fr':'French','de':'German','it':'Italian','pt':'Portuguese','nl':'Dutch','sv':'Swedish','da':'Danish','fi':'Finnish','pl':'Polish','uk':'Ukrainian','ar':'Arabic','he':'Hebrew','hi':'Hindi','th':'Thai','vi':'Vietnamese'}
SCRIPT={'zh':r'[\u4e00-\u9fff]','ja':r'[\u3040-\u30ff\u4e00-\u9fff]','ko':r'[\uac00-\ud7af]','ru':r'[\u0400-\u04ff]','uk':r'[\u0400-\u04ff]','ar':r'[\u0600-\u06ff]','he':r'[\u0590-\u05ff]','hi':r'[\u0900-\u097f]','th':r'[\u0e00-\u0e7f]'}
_NAME=re.compile(r'\b('+'|'.join(sorted((re.escape(n) for n in NAMES),key=len,reverse=True))+r')\b',re.I)
_INTO=re.compile(r'\b(?:write|say|translate|repeat|put|give|render|do)\b.{0,80}\b(?:in|into)\s+('+'|'.join(sorted((re.escape(n) for n in NAMES),key=len,reverse=True))+r')\b|\b(?:in|into)\s+('+'|'.join(sorted((re.escape(n) for n in NAMES),key=len,reverse=True))+r')\b',re.I)
def target(text:str):
    t=str(text or '')
    m=_INTO.search(t)
    if m:
        w=(m.group(1) or m.group(2) or '').lower();return NAMES.get(w)
    words=re.findall(r"[A-Za-z\u00C0-\u017F]+",t)
    hits=[NAMES[w.lower()] for w in words if w.lower() in NAMES]
    if len(hits)==1 and (len(words)<=7 or re.search(r'(?i)\b(?:now|please|translate|write|in|into)\b',t)):return hits[0]
    return None
def _tok(s:str)->str:return ' '.join(re.findall(r'[^\W_]+',(s or '').lower()))
def copied(out:str,src:str)->bool:
    a,b=_tok(out),_tok(src)
    if not a or not b:return False
    if a==b or (b in a) or (a in b):return True
    sa,sb=set(a.split()),set(b.split())
    return bool(sa) and len(sa&sb)/len(sa)>=0.77
def admitted(text:str)->bool:return bool(re.search(r"can(?:not|'t)\s+(?:reliably\s+)?(?:write|produce|translate|do that)",text or '',re.I))
def ok(text:str,lang:str,src:str)->bool:
    t=str(text or '')
    if admitted(t) and not copied(t,src):return True
    if copied(t,src):return False
    pat=SCRIPT.get(lang)
    if pat:return len(re.findall(pat,t))>=7
    return bool(t.strip())
def sorry(lang:str)->str:
    lab=LABEL.get(lang,lang or 'that language')
    return f"I can't reliably write that in {lab}, so I won't just repeat the original text."
def cue(content:str,source:str)->str:
    lang=target(content);src=str(source or '').strip()
    if not lang or not src:return ''
    lab=LABEL.get(lang,lang)
    return f"\n\nThis message is a translation request into {lab}. Translate the SOURCE text below into {lab}. Your reply must be written in {lab} itself, using that language's native script. If you cannot produce {lab}, say so in one short English sentence. Never repeat the SOURCE text unchanged.\n\nSOURCE:\n{src[:3000]}"
def polish(base:list,a:str,content:str,source:str,call)->str:
    lang=target(content)
    if not lang:return a
    src=str(source or '').strip()
    if ok(a,lang,src):return a
    lab=LABEL.get(lang,lang)
    r=call([*base,{'role':'assistant','content':a},{'role':'user','content':f'That reply is not in {lab}. Translate the SOURCE into {lab} now, in {lab} itself. If you cannot, say so in one short English sentence and do not repeat the SOURCE.\n\nSOURCE:\n{src[:3000]}'}])
    from amni.serve.haven_ami import reply_text
    b=reply_text(r)
    return b if ok(b,lang,src) else sorry(lang)
