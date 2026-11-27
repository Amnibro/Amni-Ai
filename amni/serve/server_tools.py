import html,json,os,re,urllib.parse
from html.parser import HTMLParser
from typing import Any,Dict,List
from amni.serve import atex_tools as _ax
UA='Mozilla/5.0 (X11; Linux x86_64) AmniAI/1.0'
READ=['web_search','web_fetch','haven_list_channels','haven_read_messages']
ALL=READ+['haven_post_message','haven_reply']
def _f(n:str,d:str,p:Dict[str,Any],req:List[str])->Dict:return {'type':'function','function':{'name':n,'description':d,'parameters':{'type':'object','properties':p,'required':req}}}
_S={'type':'string'};_I={'type':'integer'}
SPECS={
'web_search':_f('web_search','Search the web. Returns titles, URLs and snippets.',{'query':_S,'limit':_I},['query']),
'web_fetch':_f('web_fetch','Fetch a web page by URL and return its readable text.',{'url':_S},['url']),
'haven_list_channels':_f('haven_list_channels','List the Haven channels you can read and post in.',{},[]),
'haven_read_messages':_f('haven_read_messages','Read recent messages in a Haven channel (name or code).',{'channel':_S,'limit':_I},['channel']),
'haven_post_message':_f('haven_post_message','Post a new message in a Haven channel (name or code).',{'channel':_S,'text':_S},['channel','text']),
'haven_reply':_f('haven_reply','Reply to a Haven message by its id in a channel (name or code).',{'channel':_S,'message_id':_I,'text':_S},['channel','message_id','text'])}
def on()->bool:return os.environ.get('AMNI_TOOLS','1')=='1'
def _env(k:str,d:List[str])->List[str]:return [x.strip() for x in os.environ.get(k,','.join(d)).split(',') if x.strip()]
def allowed(req=None)->List[str]:
    cap=set(_env('AMNI_TOOLS_ALLOW',ALL));want=req if isinstance(req,list) else _env('AMNI_TOOLS_DEFAULT',READ)
    return [n for n in want if n in cap and n in SPECS]
class _Text(HTMLParser):
    def __init__(s):super().__init__();s.out=[];s.skip=0;s.title=''
    def handle_starttag(s,t,a):s.skip+=t in ('script','style','noscript','svg','template');s.out.append('\n' if t in ('p','div','br','li','tr','h1','h2','h3','h4','section','article') else '')
    def handle_endtag(s,t):s.skip-=t in ('script','style','noscript','svg','template') and s.skip>0
    def handle_data(s,d):s.out.append('' if s.skip else d);s.title=s.title or (d.strip() if s.lasttag=='title' else '')
def _get(url:str)->tuple:
    from amni.serve.code_safety import safe_urlopen
    return safe_urlopen(url,timeout=27,headers={'User-Agent':UA,'Accept-Language':'en-US,en;q=0.7'})
def _ddgs(query:str,k:int)->List[Dict[str,str]]:
    try:
        from ddgs import DDGS
        with DDGS() as d:return [{'title':r.get('title',''),'url':r.get('href') or r.get('url',''),'snippet':r.get('body','')} for r in d.text(query,max_results=k)]
    except Exception:return []
def _ddg_html(query:str,k:int)->List[Dict[str,str]]:
    try:t=_get('https://html.duckduckgo.com/html/?'+urllib.parse.urlencode({'q':query}))[0].decode('utf-8','ignore')
    except Exception:return []
    snips=re.findall(r'class="result__snippet"[^>]*>(.*?)</a>',t,re.S)
    clean=lambda s:html.unescape(re.sub(r'<[^>]+>','',s)).strip();url=lambda h:urllib.parse.parse_qs(urllib.parse.urlparse(html.unescape(h)).query).get('uddg',[html.unescape(h)])[0]
    return [{'title':clean(n),'url':url(h),'snippet':clean(snips[i]) if i<len(snips) else ''} for i,(h,n) in enumerate(re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',t,re.S)) if 'y.js' not in h][:k]
def web_search(query:str,limit:int=7)->str:
    from amni.serve.pii_egress import scrub
    q=scrub(query,source='tool') or query;k=max(1,min(int(limit or 7),17));rows=_ddgs(q,k) or _ddg_html(q,k)
    return json.dumps(rows,ensure_ascii=False) if rows else 'No results.'
def web_fetch(url:str,query:str='')->str:
    raw,ct=_get(url)
    if 'html' not in (ct or '') and 'xml' not in (ct or ''):return (raw.decode('utf-8','ignore') if (ct or '').startswith('text') or 'json' in (ct or '') else f'Non-text content ({ct}).')[:17000]
    h=raw.decode('utf-8','ignore');p=_Text();p.feed(h)
    try:import trafilatura;txt=trafilatura.extract(h,include_tables=True,include_comments=False) or ''
    except Exception:txt=''
    txt=txt or re.sub(r'\n\s*\n+','\n',re.sub(r'[ \t\r\f\v]+',' ',''.join(p.out))).strip()
    return f'{p.title}\n{url}\n{txt}'
def execute(name:str,args:Dict[str,Any],allow:List[str],query:str='',call_id:str='')->str:
    if name not in allow:return f'Tool {name} is not allowed for this request.'
    try:
        from amni.serve import haven_ami as _h
        fn={'web_search':lambda a:web_search(a.get('query',''),a.get('limit') or 7),'web_fetch':lambda a:web_fetch(a.get('url',''),query),'haven_list_channels':lambda a:_h.client().list_channels(),'haven_read_messages':lambda a:_h.client().read(a.get('channel',''),a.get('limit') or 17),'haven_post_message':lambda a:_h.client().post(a.get('channel',''),a.get('text','')),'haven_reply':lambda a:_h.client().post(a.get('channel',''),a.get('text',''),int(a.get('message_id') or 0) or None)}[name]
        out=fn(args or {});out=out if isinstance(out,str) else json.dumps(out,ensure_ascii=False)
    except Exception as e:out=f'Tool {name} failed: {type(e).__name__}: {str(e)[:300]}'
    return _ax.shrink(name,out,call_id,query) if _ax.on() else out[:int(os.environ.get('AMNI_TOOL_MAX_CHARS','17000'))]
def run(body:Dict[str,Any])->Dict[str,Any]:
    from amni.serve import gguf_runtime as _gr
    allow=allowed(body.get('amni_tools'));specs=[SPECS[n] for n in allow];msgs=list(body.get('messages') or []);trace=[]
    q=next((str(m.get('content') or '') for m in reversed(msgs) if isinstance(m,dict) and m.get('role')=='user'),'')
    for i in range(int(os.environ.get('AMNI_TOOL_ROUNDS','7'))+1):
        last=i==int(os.environ.get('AMNI_TOOL_ROUNDS','7'))
        r=_gr.chat_tools({**body,'messages':msgs,**({'tools':specs} if specs and not last else {}),'amni_atex':False});m=(r.get('choices') or [{}])[0].get('message') or {};tcs=m.get('tool_calls') or []
        if not tcs or last:r['amni_tool_trace']=trace;r['amni_tools']=allow;return r
        msgs.append({'role':'assistant','content':m.get('content') or '','tool_calls':tcs})
        for tc in tcs:
            fn=tc.get('function') or {};a=(lambda s:json.loads(s) if isinstance(s,str) and s.strip() else (s or {}))(fn.get('arguments'));out=execute(fn.get('name',''),a,allow,q,tc.get('id') or '')
            trace.append({'tool':fn.get('name'),'args':a,'chars':len(out)});msgs.append({'role':'tool','tool_call_id':tc.get('id'),'content':out})
    return r
