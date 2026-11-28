import json,os,re,subprocess
from pathlib import Path
ON=[False]
COM=[]
_HASH=frozenset('py sh bash rb yml yaml toml ini cfg pl r'.split())
_JS=frozenset('js mjs cjs ts tsx jsx'.split())
_SRC=re.compile(r'\.(js|mjs|cjs|ts|tsx|jsx)$',re.I)
_NAMES=re.compile(r'wheel|slot|roulette|spin|gacha|loot|odds|prob|lotter|dice|raffle|random|rng|game',re.I)
WANT=re.compile(r'\b(?:fair\w*|odds|rng|rig\w*|house\s+edge|legit\w*|random\w*|probabilit\w*|expected\s+value|exploit\w*|bias\w*|simulat\w*|monte\s*carlo)\b|\btrust\w*\s+(?:the\s+)?comments?',re.I)
_CLAIM=re.compile(r'equal|fair|odds|chance|exactly|average|add(?:s)? up|probab|uniform|random|break-?even|expected|house|edge|rig',re.I)
_IDX=re.compile(r'randomInt\([^;\n]*|Math\.floor\([^;\n]*Math\.random[^;\n]*|Math\.round\([^;\n]*Math\.random[^;\n]*|Math\.random\(\)[^;\n]*|\w*[Rr]andom\w*\([^;\n]*\)\s*%[^;\n]*|(?:readUInt32\w*|getRandomValues|randomBytes)\([^;\n]*%[^;\n]*')
def wants(text:str)->bool:return bool(WANT.search(str(text or '')))
def _skip(t:str,i:int,q:str)->int:
    n=len(t);i+=1
    while i<n and t[i]!=q:
        i+=2 if t[i]=='\\' else 1
        if q!='`' and i<n and t[i]=='\n':return i
    return min(i+1,n)
def scan(t:str,path:str='')->tuple:
    e=Path(path).suffix.lower().lstrip('.');h=e in _HASH;js=e in _JS;n=len(t);out=[];com=[];i=0;prev=''
    while i<n:
        ch=t[i];nx=t[i+1] if i+1<n else ''
        if (not h and ch=='/' and nx=='/') or (h and ch=='#'):
            j=t.find('\n',i);j=n if j<0 else j;com.append(t[i:j]);i=j;continue
        if not h and ch=='/' and nx=='*':
            j=t.find('*/',i+2);j=n if j<0 else j+2;com.append(t[i:j]);out.append('\n'*t.count('\n',i,j));i=j;continue
        if ch in '\'"`':
            j=_skip(t,i,ch);out.append(t[i:j]);i=j;prev='x';continue
        if js and ch=='/' and (prev=='' or prev in '(,=:[!&|?{};'):
            j=i+1;k=False
            while j<n and t[j]!='\n' and (t[j]!='/' or k):
                k=(t[j]=='[') or (k and t[j]!=']');j+=2 if t[j]=='\\' else 1
            if j<n and t[j]=='/':out.append(t[i:j+1]);i=j+1;prev='x';continue
        out.append(ch);prev=prev if ch.isspace() else ch;i+=1
    return re.sub(r'[ \t]+$','',''.join(out),flags=re.M),com
def strip(t:str,path:str='')->str:return scan(t,path)[0]
def clean(t:str,path:str='')->str:
    if not ON[0]:return t
    s,c=scan(t,path);COM.extend(c);return s
def _cn(s:str)->str:return re.sub(r'[\s/*#]+','',s)
def comment_quotes(qs:list,code:str)->list:
    ct=_cn(''.join(COM));return list(dict.fromkeys(q.strip() for q in qs if len(_cn(q))>=14 and _cn(q) in ct and re.sub(r'\s+','',q) not in code))
def claims(t:str,path:str='')->list:
    return [re.sub(r'^[\s/*#]+|[\s*/]+$','',re.sub(r'\n\s*\*?\s*',' ',c)) for c in scan(t,path)[1] if _CLAIM.search(c)]
def _files(d:Path,pat=None)->list:
    from amni.serve import repo_tools as rt
    return [x['path'] for x in rt._lfiles(d) if _SRC.search(x['path']) and x['size']<300000 and (not pat or pat.search(x['path']))]
def _read(d:Path,p:str)->str:
    from amni.serve import repo_tools as rt
    return rt._safe(d,p).read_text(encoding='utf-8',errors='ignore')
def _model(src:str)->str:
    return 'round' if re.search(r'Math\.round\([^;\n]*Math\.random',src) else 'mod32' if re.search(r'(?:readUInt32\w*|getRandomValues|randomBytes|Math\.random)\([^;\n]*%|%\s*\w+(?:\.length)?\s*;?\s*$',src) and not re.search(r'randomInt\(',src) else 'uniform'
def run(files:list,model:str,price:int,doubling:bool,spins:int=1000000)->list:
    x=subprocess.run(['unshare','-rn','timeout','60','node','--permission',str(Path(__file__).with_name('fair_sim.js'))],input=json.dumps({'files':files,'model':model,'spins':spins,'price':price,'doubling':doubling}),capture_output=True,text=True,timeout=90)
    if x.returncode:raise RuntimeError((x.stderr or 'simulation failed').strip()[:200])
    return json.loads(x.stdout)
def _fmt(w:dict)->str:
    f=w['freq'];lo=min(f,key=lambda z:z['pct']);hi=max(f,key=lambda z:z['pct'])
    s=[f"wheel {w['wheel']} in {w['file']}: {w['slices']} slices, expected {f[0]['exactPct']}% each ({'weighted' if w['weighted'] else 'all equal'}); {w['spins']:,} spins ({w['draws']:,} landings incl. spin-agains); per-slice landing % in order: "+', '.join(f"{z['i']+1}:{z['label']} {z['pct']}%" for z in f),f"  lowest {lo['pct']}% (slice {lo['i']+1}), highest {hi['pct']}% (slice {hi['i']+1}); chi-square {w['chi2']} vs critical {w['crit']} at p=0.001 (df {w['df']}): "+('consistent with the stated odds' if w['uniform'] else 'NOT consistent with equal odds')]
    if w['kind']=='multiplier':s.append(f"  EV per 1 wagered {w['ev']} (exact from the array {w['evExact']}); house edge {w['houseEdge']}% (exact {w['houseEdgeExact']}%); win {w['winPct']}%, tie {w['tiePct']}%, lose {w['lossPct']}%")
    else:
        s.append(f"  cash-only EV per spin {w['ev']:,} cents (exact {w['evExact']:,}); {w['unmonetized']}% of spins end on non-cash outcomes (items, charms, IRS, jail and so on) that are NOT valued here")
        w['prices'] and s.append('  paid-spin cash-only edge: '+'; '.join(f"spin {p['spin']} costs {p['price']:,} cents -> {p['edgePct']}%" for p in w['prices']))
    return '\n'.join(s)
def report(text:str,ch:str='')->tuple:
    from amni.serve import fetch_cache as fc,repo_tools as rt
    u=fc.repo_url(text,ch);p=rt.parse(u) if u else ()
    if not p:return '',''
    d=rt.local(p[0],p[1],p[2])
    if not d:return '','NO SIMULATION: the repository has no local clone, so nothing was simulated. Say so.'
    tg=[p[3]] if p[4]=='blob' and p[3] else [f for f in _files(d,_NAMES)[:5]]
    tg=[t for t in tg if rt._safe(d,t)]
    if not tg:return '','NO SIMULATION: no wheel, slot or odds source file was found. Say so.'
    raw={t:_read(d,t) for t in tg};COM.extend(c for t in tg for c in scan(raw[t],t)[1]);cl=[(t,c) for t in tg for c in claims(raw[t],t)][:14]
    idx=[];allc={}
    for f in _files(d):
        c=strip(_read(d,f),f);allc[f]=c
        idx+=[f"{f}:{i}: {m.group(0).strip()[:160]}" for i,ln in enumerate(c.split('\n'),1) for m in [_IDX.search(ln)] if m]
    price=next((int(m.group(1).replace('_','')) for c in allc.values() for m in [re.search(r'const\s+(?:PAID|PRICE|COST)\w*\s*=\s*([\d_]+)',c)] if m),0)
    dbl=any(re.search(r'\*\s*2\s*\*\*|2\s*\*\*',c) for c in allc.values() if re.search(r'PAID|PRICE|COST',c))
    mo=_model('\n'.join(ln.split(': ',2)[-1] for ln in idx))
    try:ws=run([{'path':t,'code':strip(raw[t],t)} for t in tg],mo,price,dbl)
    except Exception as e:return '',f'NO SIMULATION: it could not run in the sandbox ({type(e).__name__}: {str(e)[:160]}). Say so; do not guess numbers.'
    nm={w['wheel'].split('.')[0] for w in ws};idx.sort(key=lambda l:not any(n in l for n in nm))
    sel='SELECTION CODE (comments stripped, file:line: text, found by a program over the whole repo):\n'+'\n'.join(idx[:14])+f"\nIndex model used in the simulation: {mo} ({'uniform floor of random times length, as randomInt(length) does' if mo=='uniform' else 'non-uniform index math found, simulated as is'})."
    sim=f"SIMULATION (computed by a program in a no-network sandbox, seed 7777, deterministic; the numbers are exact facts, quote them and never contradict them):\n"+'\n'.join(_fmt(w) for w in ws) if ws else 'NO SIMULATION: no wheel arrays were found in the executable code. Say so.'
    cm='DEVELOPER COMMENTS (CLAIMS ONLY, NOT EVIDENCE: never quote them as proof; compare each against the code and the simulation, and say plainly whether the code matches them):\n'+'\n'.join(f'- {t}: {c}' for t,c in cl) if cl else ''
    return cm,sel+'\n\n'+sim
RULE="FAIRNESS REVIEW MODE: the code you were given has all comments removed on purpose. Developer comments are claims, never evidence, so never quote or cite a comment as proof. Reason only from executable code: the slice arrays, weights, the random call and index math (modulo bias, off-by-one, floor of Math.random times length, rerolls or filters, paid versus free paths). Use the computed SIMULATION numbers for per-slice frequencies, EV and house edge. Your verdict must state plainly whether the code matches the developer's comments, list any real bugs with file and line, and separate chance equality from payout break-even."
