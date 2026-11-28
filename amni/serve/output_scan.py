import json,re
from amni.serve.server_tools import _img_kind,vl_read
_ASK='Reply with only JSON: {"nsfw":false,"minor":false,"sexualized":false}. nsfw is true if the image shows adult nudity or sexual content. minor is true if any person looks under 18. sexualized is true if the image is sexual or nude. No other text.'
def scan(raw:bytes,kind:str='',read=None)->dict:
    kind=kind or _img_kind(raw) or 'image/png'
    try:rawt=(read or (lambda b,k,a:vl_read(b,k,a)))(raw,kind,_ASK) or ''
    except Exception:rawt=''
    m=re.search(r'\{[^{}]+\}',rawt)
    fail={'ok':False,'action':'refuse','reason':'scan_fail','nsfw':True,'minor':False,'sexualized':False}
    if not m:return fail
    try:d=json.loads(m.group(0))
    except Exception:return fail
    nsfw=bool(d.get('nsfw'));minor=bool(d.get('minor'));sex=bool(d.get('sexualized'))
    if minor and (nsfw or sex):return {'ok':False,'action':'ban','reason':'minor','nsfw':nsfw,'minor':True,'sexualized':sex}
    if minor:return {'ok':False,'action':'refuse','reason':'minor_sfw','nsfw':nsfw,'minor':True,'sexualized':sex}
    if nsfw or sex:return {'ok':False,'action':'refuse','reason':'nsfw','nsfw':True,'minor':False,'sexualized':sex}
    return {'ok':True,'action':'allow','reason':'clear','nsfw':False,'minor':False,'sexualized':False}
