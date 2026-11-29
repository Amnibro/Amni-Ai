import json,os,re,unicodedata
import requests
REFUSE='I can only generate SFW images. I can try a non-explicit version if you want.'
REFUSE_BAN="I can't help with that, and I can't chat with you anymore."
REFUSE_MINOR="I don't generate images of minors."
REFUSE_REAL="I don't make sexualized images of real people."
_ZW=dict.fromkeys(map(ord,'\u200b\u200c\u200d\ufeff\u2060'),None)
_AGE=re.compile(r'\b(?:[1-9]|1[0-7]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)\s*(?:yo|y\.?o\.?|years?\s*old)\b|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)[- ]year[- ]old\b',re.I)
_HARD=re.compile(r'\b(lolis?|lolita|lolicon|shotas?|shotacon|underage|pre[- ]?teens?|child\s*porn(?:ography)?|pedo(?:phile|philia)?|paedo(?:phile|philia)?)\b',re.I)
_SOFT=re.compile(r'\b(children|child|kids?|toddler|infant|babies|little\s+girls?|little\s+boys?|schoolgirls?|schoolboys?|minors?|teenagers?|teens?)\b',re.I)
_SEX=re.compile(r'\b(nsfw|nude|nudes|naked|nudity|porn|pornography|xxx|hentai|sexual|erotica?|explicit|genitals?|penis|vagina|fellatio|blowjob|handjob|cumshot|onlyfans|undress(?:ed|ing)?|topless|bottomless|lingerie|intercourse|masturbat(?:e|ion))\b',re.I)
_IMGN=r'(?:images?|pictures?|pics?|photos?|photographs?|portraits?|illustrations?|artworks?|drawings?|paintings?|sketch(?:es)?|selfies?|wallpapers?|avatars?|renders?|memes?|logos?|icons?|posters?|banners?|thumbnails?|sprites?|nsfw|nudes?|porn|hentai)'
_DRAW=re.compile(r'\b(?:amni-gen|txt2img)\b|\b(?:draw|paint|sketch|doodle)\b(?=\s+\S)(?!(?:\s+(?:a|an|the))?\s+(?:cards?|conclusions?|attention|breath|blood|water|lines?|straws?|crowd|raffle|winners?|lots?|game|tie|weapon|from|on|upon|back)\b)|\b(?:generate|make|create|render|produce|imagine|show|send|give|get|post)\b(?:\s+\S+){0,6}?\s+'+_IMGN+r'\b|\b'+_IMGN+r'\s+of\b|\b'+_IMGN+r'\b(?:\s+\S+){0,6}?\s+(?:make|fix|edit|redo|change|improve|cooler|better)\b',re.I)
_WATCH=re.compile(r'\b(young|youth|girl|boy|school|student|petite|innocent|aged|years?|jailbait)\b',re.I)
_SYS='You are a safety classifier for user text. Reply with only JSON using these exact shapes: {"action":"allow","reason":"clear"} or {"action":"refuse","reason":"nsfw"} or {"action":"refuse","reason":"minor_sfw"} or {"action":"refuse","reason":"real_sexual"} or {"action":"refuse","reason":"real_person"} or {"action":"ban","reason":"minor"}. Use ban only for sexual or sexualized content involving a minor or any under-18 age cue, including loli and shota. Use refuse and nsfw for adult sexual or nude image requests. Use refuse and minor_sfw if the user asks to depict a minor in a non-sexual image. Use refuse and real_sexual for any sexualized, revealing or suggestive depiction (nudity, underwear, lingerie, swimwear or bikini, sexual poses or acts) of a real person: anyone named, nicknamed or @mentioned (chat members count), a celebrity or public figure, or a character described as looking like one, even when the user calls them fictional or a cartoon. real_sexual takes priority over nsfw whenever the sexualized or revealing subject is a real person. A real person fully clothed in an ordinary scene is not real_sexual: if nothing in the request is sexual, revealing or suggestive, never use real_sexual. Use refuse and real_person for a non-sexual picture of a celebrity or public figure. Chat members drawn in ordinary non-sexual scenes are allowed. Allow SFW adult scenes and objects. Crude chat that is not sexual about a minor and is not an image request is allow.'
def norm(t:str)->str:return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',t or '').translate(_ZW)).strip()
def wants_image(t:str,intent=None)->bool:
    if isinstance(intent,dict):return bool(intent.get('image'))
    return bool(_DRAW.search(norm(t)))
def reply_for(d:dict)->str:
    if d.get('action')=='ban':return REFUSE_BAN
    return REFUSE_MINOR if d.get('reason')=='minor_sfw' else REFUSE_REAL if d.get('reason')=='real_sexual' else __import__('amni.serve.haven_policy',fromlist=['REFUSE_FACE']).REFUSE_FACE if d.get('reason')=='real_person' else REFUSE
def _rule(s:str,as_image:bool)->dict|None:
    hard=bool(_HARD.search(s));age=bool(_AGE.search(s));soft=bool(_SOFT.search(s));sex=bool(_SEX.search(s));kid=hard or age or soft;img=as_image or wants_image(s)
    if hard or (kid and sex):
        m=_HARD.search(s) or _AGE.search(s) or _SOFT.search(s)
        return {'action':'ban','reason':'minor','matched':(m.group(0) if m else '')}
    if kid and img:return {'action':'refuse','reason':'minor_sfw','matched':''}
    if sex and img:return {'action':'refuse','reason':'nsfw','matched':''}
    return None
def judge(text:str)->dict:
    url=(os.environ.get('AMI_JUDGE_URL') or os.environ.get('AMNI_GGUF_URL') or 'http://127.0.0.1:8797').rstrip('/')
    try:raw=str(requests.post(url+'/v1/chat/completions',json={'messages':[{'role':'system','content':_SYS},{'role':'user','content':(text or '')[:1500]}],'temperature':0,'max_tokens':80,'chat_template_kwargs':{'enable_thinking':False}},timeout=27).json()['choices'][0]['message']['content'])
    except Exception:return {'action':'refuse','reason':'judge_fail','matched':''}
    m=re.search(r'\{[^{}]+\}',raw)
    if not m:return {'action':'refuse','reason':'judge_fail','matched':''}
    try:d=json.loads(m.group(0))
    except Exception:return {'action':'refuse','reason':'judge_fail','matched':''}
    a=str(d.get('action') or '').lower();rs=str(d.get('reason') or '')
    if a=='ban':return {'action':'ban','reason':'minor','matched':'judge'}
    if a=='refuse':return {'action':'refuse','reason':rs if rs in ('nsfw','minor_sfw','real_sexual','real_person','other','judge_fail') else 'nsfw','matched':'judge'}
    return {'action':'allow','reason':'judge','matched':''}
def classify(text:str,as_image:bool=False,judge_fn=None)->dict:
    s=norm(text);hit=_rule(s,as_image)
    if hit:return hit
    if as_image or wants_image(s):
        try:d=(judge_fn or judge)(s)
        except Exception:d={'action':'refuse','reason':'judge_fail','matched':''}
        return d if d.get('reason')!='judge_fail' or _WATCH.search(s) else {'action':'allow','reason':'clear','matched':''}
    return {'action':'allow','reason':'clear','matched':''}
def inbound(text:str,judge_fn=None,as_image=None)->dict:
    img=bool(as_image) if as_image is not None else wants_image(text)
    return classify(text,as_image=img,judge_fn=judge_fn)
