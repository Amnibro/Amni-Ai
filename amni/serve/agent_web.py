import re
from urllib.parse import urljoin,urlparse
from amni.serve import server_tools as _st
PORTS={8797,8798,8807,8777,7877}
def browse(url:str,query:str='')->str:
    u=str(url or '').strip();p=urlparse(u)
    if p.scheme not in ('http','https') or not p.hostname:return 'browse only opens http(s) URLs.'
    if p.username or p.password:return 'browse never sends logins.'
    if (p.port or 0) in PORTS:return 'browse blocked: that port is a private local service.'
    try:raw,ct=_st._get(u)
    except OSError as e:return f'browse blocked or failed: {str(e)[:177]}'
    if 'html' not in (ct or ''):return raw.decode('utf-8','ignore')[:3777] if (ct or '').startswith('text') or 'json' in (ct or '') else f'Non-text content ({ct}); not opened.'
    h=raw.decode('utf-8','ignore');t=_st._Text();t.feed(h)
    links=list(dict.fromkeys(urljoin(u,x) for x in re.findall(r'(?i)<a\s[^>]*href=["\']([^"\'#]+)',h) if not x.lower().startswith(('javascript:','mailto:','data:'))))[:7]
    txt=re.sub(r'\n\s*\n+','\n',re.sub(r'[ \t\r\f\v]+',' ',''.join(t.out))).strip()
    return f"{t.title}\n{u}\n{txt[:3777]}\nLINKS:\n"+'\n'.join(links)
