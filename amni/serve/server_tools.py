import ast,html,json,operator,os,re,subprocess,tempfile,threading,time,urllib.parse
from datetime import date,datetime
from html.parser import HTMLParser
from typing import Any,Dict,List
from zoneinfo import ZoneInfo
from amni.serve import atex_tools as _ax,helium_tools as _ht,stock_tools as _sk,ami_memory as _am,ami_self as _as,repo_tools as _rt,fetch_cache as _fc
UA='Mozilla/5.0 (X11; Linux x86_64) AmniAI/1.0'
_TZ=ZoneInfo('America/New_York')
_OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Pow:operator.pow,ast.USub:operator.neg,ast.UAdd:operator.pos}
READ=['now','weather','date_diff','calc','web_search','web_fetch','github_repo','recall_fetched','stock_quote','self_info','image_read','generate_image','helium_docs','helium_run','haven_list_channels','haven_read_messages','albhed']
ALL=READ+['remember_fact','forget_fact','haven_post_message','haven_reply','play_havoc']
def _f(n:str,d:str,p:Dict[str,Any],req:List[str])->Dict:return {'type':'function','function':{'name':n,'description':d,'parameters':{'type':'object','properties':p,'required':req}}}
_S={'type':'string'};_I={'type':'integer'}
SPECS={
'now':_f('now','Return the current date, time, and weekday in America/New_York.',{},[]),
'date_diff':_f('date_diff','Count whole days from start (YYYY-MM-DD, default today in America/New_York) to end (YYYY-MM-DD). Use this for days until a holiday or between two dates instead of guessing.',{'start':_S,'end':_S},['end']),
'weather':_f('weather','Look up current weather for a city or place via the Open-Meteo public API. Use this instead of weather.com. If the API cannot be reached, say you cannot reach weather.',{'place':_S},['place']),
'calc':_f('calc','Evaluate a basic arithmetic expression (+ - * / // % ** and parentheses). Use this for numeric answers instead of guessing.',{'expression':_S},['expression']),
'web_search':_f('web_search','Search the web. Returns titles, URLs and snippets.',{'query':_S,'limit':_I},['query']),
'web_fetch':_f('web_fetch','Fetch a web page by URL and return its readable text. For image URLs, downloads raw image bytes and returns OCR text; never treats a downloaded image as a broken web page.',{'url':_S},['url']),
'stock_quote':_f('stock_quote','Get a live stock quote from Yahoo Finance for a ticker symbol or company name (NVDA or NVIDIA): regular-session price and change, pre-market and after-hours price and change, and timestamps in Eastern time. Use this for any stock, ETF or index price instead of web_search.',{'symbol':_S},['symbol']),
'github_repo':_f('github_repo','Read a public GitHub repository without auth. action tree lists files (optionally under path), read returns a file in complete chunks (use next_offset to continue until complete is true), grep searches every text file for a regex. Pass the repo or tree/blob URL. Use this, not web_fetch, to read code or find files such as a probabilities or config file.',{'url':_S,'action':_S,'path':_S,'pattern':_S,'offset':_I},['url']),
'recall_fetched':_f('recall_fetched','Re-read a file or page that was fetched earlier in THIS channel, by name (for example wheel.js). Use it when the user refers to a file or link from earlier without pasting it again. Returns full chunks; continue with next_offset until complete is true.',{'name':_S,'offset':_I},['name']),
'self_info':_f('self_info','Read live facts about yourself: the PC you run on, its CPU, RAM and GPU with VRAM use, your language model, vision model and context size. Call it before answering questions about your own hardware, model, size or speed; never guess.',{},[]),
'remember_fact':_f('remember_fact','Store one short fact permanently so you can recite it in future answers. Owner only, and only when the owner explicitly asks you to remember, learn or note something in this very message; never call it on your own.',{'text':_S},['text']),
'forget_fact':_f('forget_fact','Remove remembered facts matching a phrase or id (or all). Owner only, and only when the owner explicitly asks you to forget or remove something in this very message; never call it on your own.',{'query':_S},['query']),
'image_read':_f('image_read','Download an image by URL (Imgur direct i.imgur.com links, Haven /uploads with session) and return a vision-model description plus the text found by OCR. Optionally pass a question about the picture. Use this instead of web_fetch for pictures.',{'url':_S,'question':_S},['url']),
'generate_image':_f('generate_image','Generate a SFW image with Amni-Gen when the user asks you to draw or make a picture. Only SFW scenes of adults or objects; never NSFW and never minors. If the tool refuses, tell the user politely. Do not invent an /uploads path.',{'prompt':_S},['prompt']),
'helium_docs':_f('helium_docs','Search the local knowledge base of the real Helium, Gold and helium-graphics docs, stdlib and working examples. Call this with keywords before writing Helium, Goose or Gold code, and never invent syntax or commands.',{'query':_S},['query']),
'helium_run':_f('helium_run','Compile and run code in a sandbox (7 second limit, no network) with the real compiler. lang is helium (default), goose, python, c or cpp. Returns ok and the output or the compiler error. Run your code with it and fix errors before you show code.',{'code':_S,'lang':_S,'args':_S},['code']),
'albhed':_f('albhed','Translate text between English and Al Bhed (the Final Fantasy X language, a fixed letter swap). direction is to (English to Al Bhed), from (Al Bhed to English) or both (default). Use it instead of translating letters yourself.',{'text':_S,'direction':_S},['text']),
'haven_list_channels':_f('haven_list_channels','List the Haven channels you can read and post in.',{},[]),
'haven_read_messages':_f('haven_read_messages','Read recent messages in a Haven channel (name or code).',{'channel':_S,'limit':_I},['channel']),
'haven_post_message':_f('haven_post_message','Post a new message in a Haven channel (name or code).',{'channel':_S,'text':_S},['channel','text']),
'haven_reply':_f('haven_reply','Reply to a Haven message by its id in a channel (name or code).',{'channel':_S,'message_id':_I,'text':_S},['channel','message_id','text']),
'play_havoc':_f('play_havoc','Play sn0wdrift\'s Havoc game in this channel. Call only when the CURRENT message asks you to play or try. command is a Havoc command such as fish, mine, daily, wheel, wheel free, wheel paid, or bet coin 100. It posts that command as your own plain message, waits for the havoc bot, and returns one line to summarize. Never copy another user\'s or bot\'s message. Never invent commands like hc file.js (`hc` only builds Helium .amni files). Do not use give, zelle or gift unless the owner asked in this message.',{'command':_S,'channel':_S},[])}
def now_et()->datetime:return datetime.now(_TZ)
def clock_stamp()->str:
    d=now_et();ap=d.strftime('%I:%M %p').lstrip('0')
    return f"{d.strftime('%A')}, {d.strftime('%B')} {d.day}, {d.year}, {ap} {d.tzname()} (America/New_York)"
def now()->str:
    d=now_et()
    return json.dumps({'iso':d.isoformat(timespec='seconds'),'date':d.date().isoformat(),'weekday':d.strftime('%A'),'time':d.strftime('%H:%M'),'tz':'America/New_York','display':clock_stamp()},ensure_ascii=False)
def _parse_date(s:str)->date:
    t=(s or '').strip()
    if not t or t.lower() in ('now','today'):return now_et().date()
    for fmt in ('%Y-%m-%d','%Y/%m/%d','%B %d, %Y','%b %d, %Y','%B %d %Y','%m/%d/%Y'):
        try:return datetime.strptime(t,fmt).date()
        except ValueError:pass
    raise ValueError(f"unrecognized date {t!r}; use YYYY-MM-DD")
def date_diff(end:str,start:str='')->str:
    a=_parse_date(start);b=_parse_date(end);n=(b-a).days
    return json.dumps({'start':a.isoformat(),'end':b.isoformat(),'days':n},ensure_ascii=False)
def _eval(n):
    if isinstance(n,ast.Constant) and isinstance(n.value,(int,float)):return n.value
    if isinstance(n,ast.UnaryOp) and type(n.op) in _OPS:return _OPS[type(n.op)](_eval(n.operand))
    if isinstance(n,ast.BinOp) and type(n.op) in _OPS:return _OPS[type(n.op)](_eval(n.left),_eval(n.right))
    raise ValueError('unsupported expression')
def calc(expression:str)->str:
    try:v=_eval(ast.parse((expression or '').strip(),mode='eval').body);return json.dumps({'expression':(expression or '').strip(),'result':v},ensure_ascii=False)
    except Exception as e:return f"calc failed: {type(e).__name__}: {str(e)[:200]}"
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
def _img_kind(raw:bytes,ct:str='')->str:
    if not raw:return ''
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):return 'image/png'
    if raw.startswith(b'\xff\xd8\xff'):return 'image/jpeg'
    if raw.startswith((b'GIF87a',b'GIF89a')):return 'image/gif'
    if raw.startswith(b'RIFF') and b'WEBP' in raw[:16]:return 'image/webp'
    c=(ct or '').split(';')[0].strip().lower()
    return c if c.startswith('image/') and 'svg' not in c and 'html' not in c else ''
def _looks_image_url(url:str)->bool:
    u=(url or '').lower()
    return bool(re.search(r'\.(png|jpe?g|gif|webp)(\?|$)',u) or 'imgur.com' in u or '/uploads/' in u)
def _remote_image_url(url:str)->str:
    u=(url or '').strip()
    if u.startswith('/uploads/'):
        if '..' in u or '\\' in u or not re.fullmatch(r'/uploads/(?:[\w.-]+/)?[\w.-]+',u):raise ValueError('invalid Haven upload path')
        return u
    p=urllib.parse.urlparse(u)
    if (p.scheme or '').lower() not in ('http','https') or not p.hostname:raise ValueError('image_read allows only http(s) URLs or Haven /uploads paths')
    return u
def _image_candidates(url:str)->list:
    u=(url or '').strip();out=[]
    if not u:return out
    p=urllib.parse.urlparse(u);host=(p.hostname or '').lower();path=p.path or ''
    if host.endswith('imgur.com') and not host.startswith('i.'):
        ident=path.strip('/').split('/')[-1];ident=re.sub(r'\.(jpg|jpeg|png|gif|webp)$','',ident,flags=re.I)
        if ident and ident.lower() not in ('a','gallery','user','t'):
            out.extend(f'https://i.imgur.com/{ident}{ext}' for ext in ('.png','.jpg','.jpeg','.webp','.gif'))
    if u not in out:out.insert(0,u)
    return out
def _get_image(url:str)->tuple:
    from amni.serve.code_safety import safe_urlopen
    from amni.serve import haven_ami as _h
    headers={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36','Accept':'image/avif,image/webp,image/apng,image/*,*/*;q=0.8'}
    raw_url=_remote_image_url(url)
    try:
        base=(_h.cfg().get('AMI_HAVEN_URL') or '').rstrip('/')
        if raw_url.startswith('/uploads/') and base:raw_url=base+raw_url
        if base and raw_url.startswith(base+'/'):
            tok=_h.client().token()
            if tok:headers['Authorization']='Bearer '+tok
    except Exception:pass
    return safe_urlopen(raw_url,timeout=27,max_bytes=7_000_000,headers=headers,max_redirects=7)
def ocr_bytes(raw:bytes)->str:
    kind=_img_kind(raw) or 'image/png';ext={'image/jpeg':'.jpg','image/png':'.png','image/gif':'.gif','image/webp':'.webp'}.get(kind,'.png')
    fd,path=tempfile.mkstemp(suffix=ext);os.close(fd)
    try:
        open(path,'wb').write(raw)
        r=subprocess.run(['/usr/bin/tesseract',path,'stdout','-l','eng','--psm','6'],capture_output=True,timeout=27)
        return (r.stdout or b'').decode('utf-8','ignore').strip()
    finally:
        try:os.remove(path)
        except OSError:pass
_VL=threading.Lock()
VL_ASK='Describe this image in two or three sentences. Then transcribe any visible text exactly, and if it shows a math problem or equation, write the problem out. Do not identify real people or guess names. Do not infer sex, gender or identity from faces. Describe clothing, objects, setting and clearly visible actions only.'
def vl_read(raw:bytes,kind:str,ask:str='')->str:
    import base64,requests
    with _VL:
        try:return str(requests.post(os.environ.get('AMI_VISION_URL','http://127.0.0.1:8798')+'/v1/chat/completions',json={'messages':[{'role':'user','content':[{'type':'image_url','image_url':{'url':f'data:{kind};base64,'+base64.b64encode(raw).decode()}},{'type':'text','text':ask or VL_ASK}]}],'max_tokens':400,'temperature':0.1},timeout=77).json()['choices'][0]['message']['content']).strip()
        except Exception:return ''
def _described(url:str,raw:bytes,kind:str,ask:str='')->str:
    cap=vl_read(raw,kind,ask);txt=ocr_bytes(raw)
    return json.dumps({'url':url,'type':kind,'bytes':len(raw),'vision_ok':bool(cap),'vision_description':cap or '(vision model unavailable or timed out)','ocr_text':txt or '(no text found by OCR)'},ensure_ascii=False)
def image_read(url:str,question:str='')->str:
    try:_remote_image_url(url)
    except ValueError as e:return f'image_read failed: {e}'
    err=''
    for u in _image_candidates(url):
        try:raw,ct=_get_image(u)
        except Exception as e:err=f'{type(e).__name__}: {str(e)[:200]}';continue
        kind=_img_kind(raw,ct)
        if kind:return _described(u,raw,kind,question)
    return f'image_read failed: could not download image bytes from {url}'+(f' ({err})' if err else '')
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
def weather(place:str='')->str:
    from amni.serve.code_safety import safe_urlopen
    q=urllib.parse.quote(str(place or '').strip() or 'New York')
    try:raw,_=safe_urlopen('https://geocoding-api.open-meteo.com/v1/search?name='+q+'&count=1&language=en&format=json',timeout=7,headers={'User-Agent':UA,'Accept':'application/json'})
    except Exception:return "I can't reach weather right now."
    try:d=json.loads(raw.decode('utf-8','ignore'))
    except Exception:return "I can't reach weather right now."
    hits=d.get('results') or []
    if not hits:return f'No weather place matched {place!r}.'
    h=hits[0];lat,lon,name,cc=h.get('latitude'),h.get('longitude'),h.get('name') or place,h.get('country_code') or ''
    try:raw,_=safe_urlopen(f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weather_code,wind_speed_10m,relative_humidity_2m&temperature_unit=fahrenheit&wind_speed_unit=mph',timeout=7,headers={'User-Agent':UA,'Accept':'application/json'})
    except Exception:return "I can't reach weather right now."
    try:w=(json.loads(raw.decode('utf-8','ignore')) or {}).get('current') or {}
    except Exception:return "I can't reach weather right now."
    return f"{name}{(' ('+cc+')') if cc else ''}: {w.get('temperature_2m')} F, wind {w.get('wind_speed_10m')} mph, humidity {w.get('relative_humidity_2m')}%, weather code {w.get('weather_code')} (Open-Meteo)."
def web_fetch(url:str,query:str='')->str:
    if _looks_image_url(url):return image_read(url)
    if _rt.is_repo_url(url):return _rt.github_repo(url)
    raw,ct=_get(url)
    if _img_kind(raw,ct):return _described(url,raw,_img_kind(raw,ct))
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
        fn={'now':lambda a:now(),'date_diff':lambda a:date_diff(a.get('end',''),a.get('start') or ''),'weather':lambda a:weather(a.get('place') or a.get('query') or a.get('location') or ''),'calc':lambda a:calc(a.get('expression','')),'web_search':lambda a:web_search(a.get('query',''),a.get('limit') or 7),'web_fetch':lambda a:web_fetch(a.get('url',''),query),'self_info':lambda a:_as.info(),'recall_fetched':lambda a:_fc.recall(a.get('name',''),a.get('offset') or 0),'github_repo':lambda a:_rt.github_repo(a.get('url',''),a.get('action') or '',a.get('path') or '',a.get('pattern') or '',a.get('offset') or 0),'remember_fact':lambda a:_am.remember(a.get('text','')),'forget_fact':lambda a:_am.forget(a.get('query','')),'stock_quote':lambda a:_sk.quote(a.get('symbol','')),'image_read':lambda a:image_read(a.get('url',''),a.get('question') or ''),'generate_image':lambda a:__import__('amni.serve.image_gen',fromlist=['run']).run(a.get('prompt','')),'helium_docs':lambda a:_ht.docs(a.get('query','')),'helium_run':lambda a:_ht.run(a.get('code',''),a.get('lang') or 'helium',a.get('args') or ''),'albhed':lambda a:__import__('amni.serve.albhed',fromlist=['translate']).translate(a.get('text',''),a.get('direction') or 'both'),'haven_list_channels':lambda a:_h.client().list_channels(),'haven_read_messages':lambda a:_h.client().read(a.get('channel',''),a.get('limit') or 17),'haven_post_message':lambda a:_h.client().post(a.get('channel',''),a.get('text','')),'haven_reply':lambda a:_h.client().post(a.get('channel',''),a.get('text',''),int(a.get('message_id') or 0) or None),'play_havoc':lambda a:__import__('amni.serve.havoc_play',fromlist=['play']).play(a.get('command') or '',a.get('channel') or '')}[name]
        out=fn(args or {});out=out if isinstance(out,str) else json.dumps(out,ensure_ascii=False)
    except Exception as e:out=f'Tool {name} failed: {type(e).__name__}: {str(e)[:300]}'
    return out[:24777] if name in ('github_repo','helium_run','recall_fetched') else (_ax.shrink(name,out,call_id,query) if _ax.on() else out[:int(os.environ.get('AMNI_TOOL_MAX_CHARS','17000'))])
def _args(s):
    if not isinstance(s,str):return s or {}
    if not s.strip():return {}
    try:return json.loads(s)
    except json.JSONDecodeError as e:return {'_error':f'tool arguments were truncated or invalid JSON ({e})'}
def _apply(tcs,allow,q,msgs,trace,seen):
    n=0
    for tc in tcs:
        fn=tc.get('function') or {};a=_args(fn.get('arguments'))
        if isinstance(a,dict) and a.get('_error') and len(a)==1:
            out='Tool %s failed: %s. Call it again with complete, valid JSON arguments. If the code is long, send a shorter complete program.'%(fn.get('name'),a['_error'])
            trace.append({'tool':fn.get('name'),'args':a,'chars':len(out),'urls':re.findall(r'https?://[^\s<>()\[\]"\'`]+',str(out))[:77]});msgs.append({'role':'tool','tool_call_id':tc.get('id'),'content':out});yield ('tool_done',trace[-1]);n+=1;continue
        sig=(fn.get('name'),json.dumps(a or {},sort_keys=True,default=str))
        yield ('tool',{'tool':fn.get('name'),'args':a})
        out='This exact tool call was already run. Use the earlier result instead of calling it again.' if sig in seen else execute(fn.get('name',''),a,allow,q,tc.get('id') or '')
        n+=sig not in seen;seen.add(sig)
        trace.append({'tool':fn.get('name'),'args':a,'chars':len(out),'urls':re.findall(r'https?://[^\s<>()\[\]"\'`]+',str(out))[:77]});msgs.append({'role':'tool','tool_call_id':tc.get('id'),'content':out});yield ('tool_done',trace[-1])
    return n
def _flat(msgs):
    names={};out=[];res=[]
    for m in msgs:
        if m.get('role')=='assistant' and m.get('tool_calls'):names.update({tc.get('id'):f"{(tc.get('function') or {}).get('name')}({str((tc.get('function') or {}).get('arguments'))[:200]})" for tc in m['tool_calls']})
        elif m.get('role')=='tool':res+=[] if str(m.get('content')).startswith('This exact tool call') else [f"[{names.get(m.get('tool_call_id'),'tool')}]\n{str(m.get('content'))[:12777]}"]
        else:out.append(m)
    return out+[{'role':'user','content':('Tool results already fetched (do not call tools again):\n\n'+'\n\n'.join(res)[-27777:]+'\n\n' if res else '')+'Now answer the question above in plain text using these results. Put code in fenced blocks and include every part that was asked for. Do not write tool_call or function tags.'}]
def _sse_round(b:Dict[str,Any]):
    from amni.serve import gguf_runtime as _gr
    from amni.serve.tool_protocol import leaks_tool_markup
    txt='';calls={};hold=False
    for ln in _gr.chat_tools_stream(b):
        s=ln.decode('utf-8','ignore').strip()
        if not s.startswith('data:') or s.endswith('[DONE]'):continue
        dl=((json.loads(s[5:]).get('choices') or [{}])[0].get('delta')) or {}
        if dl.get('content'):
            txt+=dl['content']
            if hold or leaks_tool_markup(txt) or txt.lstrip().startswith('<tool') or txt.lstrip().startswith('```tool'):hold=True
            else:yield ('delta',dl['content'])
        for t in dl.get('tool_calls') or []:
            c=calls.setdefault(t.get('index',0),{'id':'','type':'function','function':{'name':'','arguments':''}});f=t.get('function') or {};c['id']=t.get('id') or c['id'];c['function']['name']=f.get('name') or c['function']['name'];c['function']['arguments']+=f.get('arguments') or ''
    tcs=[calls[k] for k in sorted(calls) if (calls[k].get('function') or {}).get('name')]
    r=_gr._lift_tools({'choices':[{'message':{'role':'assistant','content':txt,'tool_calls':tcs}}]})
    if hold and not ((r.get('choices') or [{}])[0].get('message') or {}).get('tool_calls'):
        vis=str(((r.get('choices') or [{}])[0].get('message') or {}).get('content') or '')
        if vis:yield ('delta',vis)
    return r
def events(body:Dict[str,Any],stream:bool=False):
    from amni.serve import gguf_runtime as _gr
    from amni.serve.tool_protocol import FALLBACK,leaks_tool_markup,strip_tool_calls
    allow=allowed(body.get('amni_tools'));specs=[SPECS[n] for n in allow];msgs=list(body.get('messages') or []);trace=[];rounds=int(os.environ.get('AMNI_TOOL_ROUNDS','7'));t_dec=float(os.environ.get('AMNI_TOOL_TEMP','0.17'));seen=set();r={};m={};tcs=[];done=False
    q=next((str(m.get('content') or '') for m in reversed(msgs) if isinstance(m,dict) and m.get('role')=='user'),'')
    for i in range(rounds+1):
        last=i==rounds or time.monotonic()>=float(body.get('amni_deadline') or 'inf')
        b={**body,'messages':msgs,'temperature':(body.get('temperature') if last or not specs else t_dec),**({'tools':specs} if specs and not last else {}),'amni_atex':False}
        try:
            r=(yield from _sse_round(b)) if stream else _gr.chat_tools(b)
        except Exception:
            if not r:raise
            break
        m=(r.get('choices') or [{}])[0].get('message') or {};tcs=list(m.get('tool_calls') or [])
        if tcs and not last:
            msgs.append({'role':'assistant','content':strip_tool_calls(m.get('content') or '') or '','tool_calls':tcs});done=True
            if (yield from _apply(tcs,allow,q,msgs,trace,seen)):done=False;continue
        break
    raw=str(m.get('content') or '');text=strip_tool_calls(raw) or ''
    if tcs or leaks_tool_markup(raw) or leaks_tool_markup(text):
        if tcs and not done:msgs.append({'role':'assistant','content':text,'tool_calls':tcs});yield from _apply(tcs,allow,q,msgs,trace,seen)
        b={**body,'messages':_flat(msgs),'temperature':body.get('temperature',0.7),'amni_atex':False}
        try:
            r=(yield from _sse_round(b)) if stream else _gr.chat_tools(b)
        except Exception:
            raw=str(m.get('content') or '');text=strip_tool_calls(raw) or '';tcs=list(m.get('tool_calls') or [])
            if not text:text=FALLBACK;m['content']=text;m.pop('tool_calls',None)
            if r.get('choices'):r['choices'][0]['message']=m;r['choices'][0]['finish_reason']='stop'
            r['amni_tool_trace']=trace;r['amni_tools']=allow;yield ('done',r);return
        m=(r.get('choices') or [{}])[0].get('message') or {};raw=str(m.get('content') or '');text=strip_tool_calls(raw) or '';tcs=list(m.get('tool_calls') or [])
        if tcs or leaks_tool_markup(raw) or leaks_tool_markup(text) or not text:text=FALLBACK;m['content']=text;m.pop('tool_calls',None)
        else:m['content']=text
        if r.get('choices'):r['choices'][0]['message']=m;r['choices'][0]['finish_reason']='stop'
    else:
        m['content']=text
        if r.get('choices'):r['choices'][0]['message']=m
    r['amni_tool_trace']=trace;r['amni_tools']=allow;yield ('done',r)
def run(body:Dict[str,Any])->Dict[str,Any]:return next(v for k,v in events(body) if k=='done')
