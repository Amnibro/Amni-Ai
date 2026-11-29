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
