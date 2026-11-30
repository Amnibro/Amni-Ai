import json,os,re,sqlite3,threading,time
from pathlib import Path
import requests
CAP_USER=12;CAP_TOPIC=9;CAP_FACT=177;CAP_BLOCK=777
_LK=threading.Lock()
_SECRET=re.compile(r'(?i)pass(?:word|wd|phrase)|\bpin\b|token|secret|api[ _-]?key|bearer|private key|credit card|\bssn\b|\b[A-Za-z0-9+/_-]{32,}\b|\bsk-[A-Za-z0-9]{8,}|\b\d{9,}\b')
_FORGET=re.compile(r"(?i)\b(?:forget|delete|erase|wipe|clear)\b.{0,24}\b(?:me|my (?:memory|memories|data|info|facts))\b|\bforget (?:everything|all) (?:about|you know about) me\b")
_SHOW=re.compile(r"(?i)\bwhat (?:do you|can you) (?:remember|know) about me\b|\bwhat have you (?:saved|remembered) (?:about|on) me\b")
def _db()->sqlite3.Connection:
    d=Path(os.path.expanduser(os.environ.get('AMI_HOME','~/.local/share/ami')));d.mkdir(parents=True,exist_ok=True);p=d/'bot_memory.db';fresh=not p.exists()
    c=sqlite3.connect(str(p),timeout=17);c.execute('PRAGMA journal_mode=WAL')
    c.execute('CREATE TABLE IF NOT EXISTS user_facts(user_id TEXT,fact TEXT,at REAL,PRIMARY KEY(user_id,fact))')
    c.execute('CREATE TABLE IF NOT EXISTS topic_facts(channel TEXT,topic TEXT,fact TEXT,at REAL,PRIMARY KEY(channel,topic,fact))')
    c.execute('CREATE TABLE IF NOT EXISTS user_prefs(user_id TEXT,key TEXT,value TEXT,at REAL,PRIMARY KEY(user_id,key))')
    if fresh:os.chmod(p,0o600)
    return c
def _x(sql:str,a:tuple=()):
    with _LK:
        c=_db()
        try:
            r=c.execute(sql,a);out=r.fetchall();c.commit();return out,r.rowcount
        finally:c.close()
def clean(t:str,who:str='')->str:
    from amni.serve import priv_out as _po
    s=' '.join(str(t or '').split())[:CAP_FACT]
    from amni.serve import haven_policy as _hp
    return '' if (not s or _SECRET.search(s) or _hp.injection(s)) else _po.scrub(s,who=who)
def _words(t:str)->set:return {w for w in re.findall(r'[a-z0-9]{4,}',str(t or '').lower())}
def add_user(uid:str,fact:str,who:str='')->bool:
    f=clean(fact,who);u=str(uid or '').strip()
    if not f or not u:return False
    _x('INSERT OR REPLACE INTO user_facts VALUES(?,?,?)',(u,f,time.time()));_x('DELETE FROM user_facts WHERE user_id=? AND fact NOT IN(SELECT fact FROM user_facts WHERE user_id=? ORDER BY at DESC LIMIT ?)',(u,u,CAP_USER));return True
def add_topic(channel:str,topic:str,fact:str,who:str='')->bool:
    f=clean(fact,who);t=re.sub(r'[^a-z0-9 -]','',str(topic or '').lower()).strip()[:24];ch=str(channel or '').strip()
    if not f or not t or not ch:return False
    _x('INSERT OR REPLACE INTO topic_facts VALUES(?,?,?,?)',(ch,t,f,time.time()));_x('DELETE FROM topic_facts WHERE channel=? AND fact NOT IN(SELECT fact FROM topic_facts WHERE channel=? ORDER BY at DESC LIMIT ?)',(ch,ch,CAP_TOPIC*3));return True
def user_facts(uid:str)->list:return [r[0] for r in _x('SELECT fact FROM user_facts WHERE user_id=? ORDER BY at DESC LIMIT ?',(str(uid or ''),CAP_USER))[0]]
def topic_facts(channel:str,text:str='')->list:
    w=_words(text);rows=_x('SELECT topic,fact FROM topic_facts WHERE channel=? ORDER BY at DESC LIMIT ?',(str(channel or ''),CAP_TOPIC*3))[0]
    hit=[f"{t}: {f}" for t,f in rows if w&_words(t+' '+f)]
    return hit[:CAP_TOPIC]
def forget_user(uid:str)->int:return _x('DELETE FROM user_facts WHERE user_id=?',(str(uid or ''),))[1]
def block(uid:str,user:str,channel:str,text:str='')->str:
    u=user_facts(uid);t=topic_facts(channel,text);out=''
    if u:out+=f"WHAT YOU REMEMBER ABOUT {user} (their own past messages; may be outdated, use only when relevant, never recite it unprompted):\n"+'\n'.join('- '+x for x in u)
    if t:out+=('\n\n' if out else '')+"NOTES ON TOPICS DISCUSSED IN THIS CHANNEL (may be outdated):\n"+'\n'.join('- '+x for x in t)
    return out[:CAP_BLOCK]
def command(uid:str,text:str)->str:
    t=str(text or '')
    if _FORGET.search(t) and not re.search(r'(?i)\bforget (?:that|this|the)\b',t):n=forget_user(uid);return f'Done, I forgot everything I had saved about you ({n} note{"" if n==1 else "s"}).'
    if _SHOW.search(t):
        f=user_facts(uid);return ('Here is what I have saved about you:\n'+'\n'.join('- '+x for x in f)) if f else 'I have nothing saved about you yet.'
    return ''
_SYS='You keep short memory notes for a chat bot. Given the old notes and one exchange, reply with ONLY JSON: {"user":["..."],"topic":"short label","topic_facts":["..."]}. "user": up to 2 durable facts the USER stated about themselves (interests, projects). "topic": a 1-3 word label for what was discussed. "topic_facts": up to 2 short factual takeaways about the topic. Never include passwords, keys, tokens, contact details, addresses, or anyone\'s real full name. Never record a speaking style, voice or persona someone asked the bot to use, or the bot confirming one; those belong to that user only. Skip jokes, insults, commands, and anything the user did not clearly state. Each item under 140 characters. Use empty lists when nothing qualifies.'
def distill(user:str,said:str,reply:str,old:list,url:str='')->dict:
    u=(url or os.environ.get('AMNI_GGUF_URL') or '').rstrip('/')
    if not u:return {}
    try:
        raw=str(requests.post(u+'/v1/chat/completions',json={'messages':[{'role':'system','content':_SYS},{'role':'user','content':f"Old notes about {user}: {old}\nUSER {user}: {str(said)[:500]}\nBOT: {str(reply)[:300]}"}],'temperature':0,'max_tokens':177,'chat_template_kwargs':{'enable_thinking':False}},timeout=47).json()['choices'][0]['message']['content'])
        m=re.search(r'\{.*\}',raw,re.S);d=json.loads(m.group(0)) if m else {}
    except Exception:return {}
    return d if isinstance(d,dict) else {}
def learn(uid:str,user:str,channel:str,said:str,reply:str,who:str='',url:str='')->int:
    s=str(said or '')
    if len(s)<24 or not str(uid or '').strip():return 0
    d=distill(user,s,reply,user_facts(uid),url);n=0
    for f in (d.get('user') or [])[:2]:n+=bool(isinstance(f,str) and add_user(uid,f,who))
    for f in (d.get('topic_facts') or [])[:2]:n+=bool(isinstance(f,str) and add_topic(channel,str(d.get('topic') or ''),f,who))
    return n
def learn_async(*a,**k)->None:
    def run():
        try:learn(*a,**k)
        except Exception:pass
    threading.Thread(target=run,name='bot-memory',daemon=True).start()
def set_pref(uid:str,key:str,value:str,who:str='')->bool:
    u,k,v=str(uid or '').strip(),str(key or '').strip()[:40],clean(value,who)
    if not (u and k and v):return False
    _x('INSERT OR REPLACE INTO user_prefs VALUES(?,?,?,?)',(u,k,v,time.time()));return True
def get_pref(uid:str,key:str)->str:
    rows=_x('SELECT value FROM user_prefs WHERE user_id=? AND key=?',(str(uid or ''),str(key or '')))[0]
    return rows[0][0] if rows else ''
def clear_pref(uid:str,key:str)->None:
    _x('DELETE FROM user_prefs WHERE user_id=? AND key=?',(str(uid or ''),str(key or '')))
def apply_style(uid:str,it:dict,who:str='')->str:
    if not isinstance(it,dict):it={}
    if it.get('stop_style'):clear_pref(uid,'style');return ''
    st=str(it.get('style') or '').strip()
    if st:
        set_pref(uid,'style',st,who);return st
    return get_pref(uid,'style')
def style_block(uid:str,it:dict,who:str)->str:
    st=apply_style(uid,it,who)
    return '' if not st else f"STYLE: Write this reply in this voice or manner: {st}. You remain {who}. Answer the user\'s actual message in that voice. Do not announce, confirm, or discuss the style unless they asked about the style itself. If their message is only a style request, reply briefly already in that style. If a name or reference is ambiguous, use the recent conversation to make a reasonable in-style guess, or ask one short in-style question while still answering."
