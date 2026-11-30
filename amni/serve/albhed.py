import re
EN='abcdefghijklmnopqrstuvwxyz';AB='ypltavkrezgmshubxncdijfqow'
_TO=str.maketrans(EN+EN.upper(),AB+AB.upper());_FROM=str.maketrans(AB+AB.upper(),EN+EN.upper())
ASK=re.compile(r"(?i)\bal[\s'-]*bhed\b")
_QUOTE=re.compile(r'["\u201c`]([^"\u201d`]{1,400})["\u201d`]')
_AFTER=re.compile(r"(?i)(?:translate|say|write|speak|decode|encode|convert|mean|means|in al[\s'-]*bhed)\s*[:,-]?\s*(.{1,400})$")
def to_albhed(t:str)->str:return str(t or '').translate(_TO)
def from_albhed(t:str)->str:return str(t or '').translate(_FROM)
def translate(text:str,direction:str='both')->str:
    d=str(direction or 'both').lower();t=str(text or '')
    if d in ('to','english_to_albhed','en'):return to_albhed(t)
    if d in ('from','albhed_to_english','ab'):return from_albhed(t)
    return f'English to Al Bhed: {to_albhed(t)}\nAl Bhed to English: {from_albhed(t)}'
def payload(text:str)->str:
    t=re.sub(r'@\S+\s*','',str(text or '')).strip();q=_QUOTE.search(t)
    if q:return q.group(1).strip()
    a=_AFTER.search(re.sub(r"(?i)\bal[\s'-]*bhed\b",'',t))
    return (a.group(1) if a else '').strip(' ?.!')
def context(text:str)->str:
    if not ASK.search(str(text or '')):return ''
    p=payload(text);tab=', '.join(f'{e}={a}' for e,a in zip(EN,AB))
    return '\n\nAL BHED CIPHER (a fixed one-to-one letter swap, case kept, other characters unchanged; computed by a program, never guess letters yourself). English to Al Bhed: '+tab+'. Al Bhed to English is the reverse. Use the albhed tool for any other text.'+(f'\nPre-computed for the text {p!r}:\n{translate(p)}\nUse whichever direction the user asked for. If the text is not valid English or Al Bhed words, say so.' if p else '')
def check(text:str,question:str,sample:str='hello world')->str:
    import json
    from amni.serve import helium_tools as ht
    if not ASK.search(str(question or '')):return ''
    for l,c in ht.blocks(text,'helium' if ht.wants(question) else ''):
        r=json.loads(ht.run(c,l,sample));o=str(r.get('output') or '').strip()
        if r.get('ok') and to_albhed(sample) not in o and from_albhed(sample) not in o:return f"The program ran, but for the input {sample!r} (passed as program arguments) it printed {o[:80]!r}; Al Bhed for it is {to_albhed(sample)!r} (English to Al Bhed) or {from_albhed(sample)!r} (Al Bhed to English). Read the text from the program arguments and map each letter with the letter table above, for example a lookup string indexed by c - 'a', keeping case."
    return ''
