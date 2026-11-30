import json,os,re,subprocess
from pathlib import Path
ON=[False]
COM=[]
SUM=['']
_HASH=frozenset('py sh bash rb yml yaml toml ini cfg pl r'.split())
_JS=frozenset('js mjs cjs ts tsx jsx'.split())
_SRC=re.compile(r'\.(js|mjs|cjs|ts|tsx|jsx)$',re.I)
_NAMES=re.compile(r'wheel|slot|roulette|spin|gacha|loot|odds|prob|lotter|dice|raffle|random|rng|game',re.I)
WANT=re.compile(r'\b(?:fair\w*|odds|rng|rig\w*|house\s+edge|legit\w*|random\w*|probabilit\w*|expected\s+value|exploit\w*|bias\w*|simulat\w*|monte\s*carlo)\b|\btrust\w*\s+(?:the\s+)?comments?',re.I)
_CLAIM=re.compile(r'equal|fair|odds|chance|exactly|average|add(?:s)? up|probab|uniform|random|break-?even|expected|house|edge|rig',re.I)
_IDX=re.compile(r'randomInt\([^;\n]*|Math\.floor\([^;\n]*Math\.random[^;\n]*|Math\.round\([^;\n]*Math\.random[^;\n]*|Math\.random\(\)[^;\n]*|\w*[Rr]andom\w*\([^;\n]*\)\s*%[^;\n]*|(?:readUInt32\w*|getRandomValues|randomBytes)\([^;\n]*%[^;\n]*')
_PORT=re.compile(r'\b(?:re-?write|port(?:ing)?|translate|convert|implement)\b|\b(?:in|into|to)\s+(?:helium|goose|gold)\b',re.I)
def asked(text:str)->str:
    t=re.sub(r'(?ms)\[quote\].*?\[/quote\]','',str(text or ''),flags=re.I)
    t=re.sub(r'(?m)^[ \t]*>[ \t]?.*\n?','',t)
    return t.strip()
def wants(text:str)->bool:
    t=asked(text)
    return bool(WANT.search(t) and not _PORT.search(t))
def money(cents,places=2)->str:return f"USD {cents/100:,.{places}f}"
def md(t:str)->str:return str(t or '').replace('$','\\$')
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
    s.append('  exact slice counts by outcome (counted by a program, trust these): '+', '.join(f'{k} x{v}' for k,v in w['groups'].items()))
    s.append('  this is a '+('betting wheel: the wager is multiplied by the slice value' if w['kind']=='multiplier' else 'prize wheel: cash, items, charms and penalties, no multipliers'))
    if w['kind']=='multiplier':s.append(f"  multipliers sum to {w['sumTimes']} over {w['slices']} slices; slices that win (above 1x): {w['winSlices']}, tie (exactly 1x): {w['tieSlices']}, lose (below 1x, zeros included): {w['loseSlices']}, zero payout: {w['zeroSlices']}")
    if w['kind']=='multiplier':s.append(f"  EV per 1 wagered {w['ev']} (exact from the array {w['evExact']}); house edge {w['houseEdge']}% (exact {w['houseEdgeExact']}%); win {w['winPct']}%, tie {w['tiePct']}%, lose {w['lossPct']}%")
    else:
        s.append(f"  cash-only EV per spin {w['ev']:,} cents (exact {w['evExact']:,}); {w['unmonetized']}% of spins end on non-cash outcomes (items, charms, IRS, jail and so on) that are NOT valued here")
        w['prices'] and s.append('  paid-spin cash-only edge: '+'; '.join(f"spin {p['spin']} costs {p['price']:,} cents -> {p['edgePct']}%" for p in w['prices']))
    return '\n'.join(s)
def checks(ws:list,text:str)->str:
    T=re.sub(r'\s+',' ',re.sub(r'//|/\*|\*/','',text));out=[];ev=lambda ok,y,n:y if ok else n
    for m in re.finditer(r'(\d+)\s+equal\s+slices',T):out.append(ev(all(w['slices']==int(m.group(1)) and not w['weighted'] for w in ws),f"MATCH: every wheel has exactly {m.group(1)} slices and no weights, so the slices are equal in the code",'MISMATCH: slice counts are '+', '.join(f"{w['wheel']} {w['slices']}" for w in ws)+' or weights exist')+' (claim: equal slices)')
    for m in re.finditer(r'exactly\s+1\s+in\s+(\d+)',T):out.append(ev(all(abs(f['exactPct']-100/int(m.group(1)))<0.001 and w['uniform'] for w in ws for f in w['freq']),f"MATCH: every slice is exactly 1 in {m.group(1)} in the code and the simulation agrees (chi-square passes)",f"MISMATCH: slice chances are not all 1 in {m.group(1)} or the simulation disagrees")+' (claim: every slice 1 in N)')
    for m in re.finditer(r'add(?:s)?\s+up\s+to\s+(\d+)',T):out.append(ev(all(w['sumTimes']==int(m.group(1)) for w in ws if w['sumTimes'] is not None),f"MATCH: the bet multipliers sum to {m.group(1)}, so the average payout is 1x and the house edge is 0%",'MISMATCH: multipliers sum to '+', '.join(str(w['sumTimes']) for w in ws if w['sumTimes'] is not None))+' (claim: multipliers add up to N)')
    for m in re.finditer(r'(\d+)\s+slices\s+each,\s*(\d+)\s+ties',T):out.append(ev(all(w['winSlices']==int(m.group(1))==w['loseSlices'] and w['tieSlices']==int(m.group(2)) for w in ws if w['sumTimes'] is not None),f"MATCH: the bet wheel has {m.group(1)} winning, {m.group(1)} losing and {m.group(2)} tie slices",'MISMATCH: bet wheel has '+', '.join(f"{w['winSlices']} win, {w['loseSlices']} lose, {w['tieSlices']} tie" for w in ws if w['sumTimes'] is not None))+' (claim: wins as often as loses)')
    for w in ws:
        if w['kind']=='cash' and re.search(r'pays\s+a\s+little\s+on\s+average',T) and not w['prices']:out.append(ev(w['evExact']>0,f"MATCH: {w['wheel']} has a positive cash-only EV of {w['evExact']:,} cents per spin",f"MISMATCH: {w['wheel']} cash-only EV is {w['evExact']:,} cents per spin")+' (claim: pays a little on average)')
        if w['prices'] and re.search(r'gives\s+back\s+about\s+what\s+it\s+costs',T):out.append(f"UNVERIFIED: {w['wheel']} cash-only return is {100*w['evExact']/w['prices'][0]['price']:.1f}% of the first spin price; {w['unmonetizedExact']}% of spins end on items, charms or penalties that were not valued, so the claim that the first spin returns about its cost cannot be confirmed from the code alone (claim: first paid spin gives back about its cost)")
    return 'CLAIM CHECKS (computed by a program from the code and simulation; the numeric claims in the developer comments, checked one by one; trust these):\n'+('\n'.join('- '+x for x in out)+'\n'+ev(all(x.startswith(('MATCH','UNVERIFIED')) for x in out),'OVERALL: every claim that could be checked MATCHES the executable code'+(' (the UNVERIFIED ones could not be checked from code alone).' if any(x.startswith('UNVERIFIED') for x in out) else '.'),'OVERALL: at least one claim in the comments does NOT match the code; say which.') if out else '- no numeric claims in the comments could be checked automatically; say which parts you could not verify.')
def summary(ws:list,idx:list,nm:set)->str:
    def one(w):
        f=w['freq'];lo=min(z['pct'] for z in f);hi=max(z['pct'] for z in f);t=f"{w['wheel']}: every slice lands {lo}% to {hi}% (expected {f[0]['exactPct']}%), chi-square {'passes' if w['uniform'] else 'FAILS'}"
        if w['kind']=='multiplier':return t+f"; EV {w['ev']} per 1 wagered, house edge {w['houseEdge']}% (exact {w['houseEdgeExact']}%); win {w['winPct']}%, tie {w['tiePct']}%, lose {w['lossPct']}%"
        t+=f"; cash-only EV {money(w['evExact'])} per spin, items and charms not valued"
        return t+('; cash-only edge per paid spin: '+', '.join(f"{p['edgePct']}% (spin {p['spin']}, price {money(p['price'],0)})" for p in w['prices']) if w['prices'] else '')
    sl=[l for l in idx if any(n in l for n in nm)][:4]
    return f"Simulation ({ws[0]['spins']:,} spins per wheel, seed 7777, sandbox with no network):\n"+'\n'.join('- '+one(w) for w in ws)+('\nSelection code: '+'; '.join(l.split(': ',1)[0]+' '+l.split(': ',2)[-1] for l in sl) if sl else '')
def report(text:str,ch:str='')->tuple:
    SUM[0]=''
    from amni.serve import fetch_cache as fc,repo_tools as rt
    u=fc.repo_url(text,ch);p=rt.parse(u) if u else ()
    if not p:return '','',''
    d=rt.local(p[0],p[1],p[2])
    if not d:return '','NO SIMULATION: the repository has no local clone, so nothing was simulated. Say so.',''
    pre=re.compile(r'wheel|slot|roulette|gacha|loot|odds|lotter|raffle|dice|spin',re.I)
    ix=[rt.parse(v['url'])[3] for v in fc._idx().get(ch,{}).values() if rt.parse(v['url']) and rt.parse(v['url'])[:2]==p[:2]]
    nf=_files(d,_NAMES);tg=list(dict.fromkeys(([p[3]] if p[4]=='blob' and p[3] else [])+ix+[f for f in nf if pre.search(f)]+nf))
    tg=[t for t in tg if t and rt._safe(d,t) and _SRC.search(t)][:12]
    if not tg:return '','NO SIMULATION: no wheel, slot or odds source file was found. Say so.',''
    raw={t:_read(d,t) for t in tg};COM.extend(c for t in tg for c in scan(raw[t],t)[1])
    idx=[];allc={}
    for f in _files(d):
        c=strip(_read(d,f),f);allc[f]=c
        idx+=[f"{f}:{i}: {m.group(0).strip()[:160]}" for i,ln in enumerate(c.split('\n'),1) for m in [_IDX.search(ln)] if m]
    price=next((int(m.group(1).replace('_','')) for c in allc.values() for m in [re.search(r'const\s+(?:PAID|PRICE|COST)\w*\s*=\s*([\d_]+)',c)] if m),0)
    dbl=any(re.search(r'\*\s*2\s*\*\*|2\s*\*\*',c) for c in allc.values() if re.search(r'PAID|PRICE|COST',c))
    mo=_model('\n'.join(ln.split(': ',2)[-1] for ln in idx))
    try:ws=run([{'path':t,'code':strip(raw[t],t)} for t in tg],mo,price,dbl)
    except Exception as e:return '',f'NO SIMULATION: it could not run in the sandbox ({type(e).__name__}: {str(e)[:160]}). Say so; do not guess numbers.',''
    nm={w['wheel'].split('.')[0] for w in ws};idx.sort(key=lambda l:not any(n in l for n in nm));idx=[l for l in idx if any(n in l for n in nm)] or idx
    sel='SELECTION CODE (comments stripped, file:line: text, found by a program over the whole repo):\n'+'\n'.join(idx[:14])+f"\nIndex model used in the simulation: {mo} ({'uniform floor of random times length, as randomInt(length) does' if mo=='uniform' else 'non-uniform index math found, simulated as is'})."
    sim=f"SIMULATION (computed by a program in a no-network sandbox, seed 7777, deterministic; the numbers are exact facts, quote them and never contradict them):\n"+'\n'.join(_fmt(w) for w in ws) if ws else 'NO SIMULATION: no wheel arrays were found in the executable code. Say so.'
    cl=[(t,c) for t in dict.fromkeys(w['file'] for w in ws) for c in claims(raw[t],t)][:14]
    ck=checks(ws,' '.join(c for t in dict.fromkeys(w['file'] for w in ws) for c in scan(raw[t],t)[1])) if ws else ''
    cm='DEVELOPER COMMENTS (CLAIMS ONLY, NOT EVIDENCE: never quote them as proof; compare each against the code and the simulation, and say plainly whether the code matches them):\n'+'\n'.join(f'- {t}: {c}' for t,c in cl)+'\n\n'+ck if cl else ck
    cd='\n\n'.join(f"EXECUTABLE CODE of {t} (comments removed, line numbers preserved):\n{strip(raw[t],t).strip()[:6000]}" for t in dict.fromkeys(w['file'] for w in ws))[:12000]
    SUM[0]=summary(ws,idx,nm);pin_sim(ws,f'{p[0]}/{p[1]}')
    return cm,sel+'\n\n'+sim,cd
def finish(a:str)->str:return a.rstrip()+'\n\n'+md(SUM[0]) if a and SUM[0] else a
def unquote(a:str,bad:list)->str:
    for q in bad:a=a.replace(f'"{q}"',q).replace(f'`{q}`',q).replace(f'“{q}”',q)
    return a
RULE="FAIRNESS REVIEW MODE (answer in 3 to 5 friendly full sentences, no tables, no lists, no headings; open with a VERDICT line that says plainly whether the code matches the developer's comments, taken from the CLAIM CHECKS, then name any real bug you can point to in the executable code with file and line, or say you found none; a program appends the simulation numbers after your reply, so do not repeat them; never put quote marks around comment text, restate claims in your own words; the free and paid wheels are prize wheels with no multipliers, multipliers exist only on the bet wheel): the code you were given has all comments removed on purpose. Developer comments are claims, never evidence, so never quote or cite a comment as proof. Reason only from executable code: the slice arrays, weights, the random call and index math (modulo bias, off-by-one, floor of Math.random times length, rerolls or filters, paid versus free paths). Use the computed SIMULATION numbers for per-slice frequencies, EV and house edge. Your verdict must state plainly whether the code matches the developer's comments, list any real bugs with file and line, and separate chance equality from payout break-even."
_SL=re.compile(r'(?i)\b(\d{1,3})\s+(?:distinct\s+|different\s+|equal\s+|unique\s+|possible\s+)?(?:slices|segments|outcomes|sections|prizes)\b')
_PCT=re.compile(r'(\d{1,3}(?:\.\d+)?)\s*%')
def _bot()->str:
    from amni.serve import haven_ami as ha;return ha.name().lower()
def pin_sim(ws:list,repo:str,bot:str='')->None:
    from amni.serve import agent_learn as al
    for w in ws:
        f=w['freq'];al.pin(f"wheel:{repo}:{w['wheel']}",f"{w['wheel']} in {w['file']}: {w['slices']} slices, {'weighted' if w['weighted'] else 'all equal'}, each lands {min(z['pct'] for z in f)}% to {max(z['pct'] for z in f)}% over {w['spins']:,} spins (expected {f[0]['exactPct']}%), {'uniform' if w['uniform'] else 'NOT uniform'}",'fair_sim seed 7777',bot or _bot())
def wheel_facts(bot:str='')->list:
    from amni.serve import agent_learn as al
    return [(k,f['value']) for k,f in al.load(bot or _bot()).items() if k.startswith('wheel:') and f['tier']=='permanent']
def conflict(a:str,facts:list)->str:
    bad=[]
    for k,v in facts:
        n=re.search(r'(\d+) slices',v);n=int(n.group(1)) if n else 0;eq='all equal' in v;ex=re.search(r'expected ([\d.]+)%',v);ex=float(ex.group(1)) if ex else 0
        bad+=[f'{m.group(1)} slices (verified: {n})' for m in _SL.finditer(a or '') if n and int(m.group(1))!=n]
        if eq and ex and re.search(r'(?i)wheel|slice|spin',a or ''):bad+=[f'{x}% per outcome (verified: about {ex}% each, all equal)' for x in dict.fromkeys(_PCT.findall(a or '')) if abs(float(x)-ex)>1.5 and float(x)<100]
        if eq and re.search(r'(?i)\b(?:varying|different|unequal|weighted|non-?uniform)\s+(?:probabilit|odds|chances|weights)',a or ''):bad.append('varying probabilities (verified: all equal)')
    return '; '.join(dict.fromkeys(bad))
def defer(a:str,recheck=None,call=None,base=None,bot:str='')->str:
    fx=wheel_facts(bot);bad=conflict(a,fx)
    if not bad:return a
    if recheck:
        try:recheck();fx=wheel_facts(bot);bad=conflict(a,fx)
        except Exception:pass
    if not bad:return a
    note='VERIFIED FACTS (from the full-file simulation, seed 7777; they win over anything read in partial chunks):\n'+'\n'.join(f'- {v}' for k,v in fx)
    if call and base:
        try:
            r=call([*base,{'role':'assistant','content':a},{'role':'user','content':f'Your draft contradicts verified facts: {bad}.\n{note}\nRewrite the answer so it agrees with these facts. A file read in chunks is partial: never describe the whole wheel from chunks. Reply with only the corrected answer.'}])
            b=((r.get('choices') or [{}])[0].get('message') or {}).get('content') or ''
            if b and not conflict(b,fx):return b
        except Exception:pass
    return 'Going by my verified full-file simulation (seed 7777, no network): '+' '.join(v.rstrip('.')+'.' for k,v in fx)

