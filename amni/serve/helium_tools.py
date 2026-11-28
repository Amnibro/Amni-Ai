import json,os,re,select,shutil,subprocess,sys,tempfile
from pathlib import Path
_WANT=re.compile(r'\bhelium\b|\bgoose\b|\.amni\b|\bgold (?:ui|build|file|pack|code|program)|helium-graphics|\bhc (?:check|build|file)',re.I)
_BLOCK=re.compile(r'```([\w+#.-]*)[ \t]*\n(.*?)```',re.S)
_EXT={'helium':'.amni','amni':'.amni','he':'.he','goose':'.goose','python':'.py','py':'.py','javascript':'.js','js':'.js','c':'.c','cpp':'.cpp','c++':'.cpp'}
_BADCLI=re.compile(r'println!|\blet mut\b|std::io|\bhc chat\b')
_BADCLAIM=re.compile(r'gold\s+build\b[^.\n]*\b(?:-o\s+\S*\.wasm|\S*\.wasm)\b|(?:amni-gen)[^\n.]{0,100}(?:wasm|webassembly)|(?:wasm|webassembly)[^\n.]{0,100}amni-gen',re.I)
_LANG={'helium':(r'\bhelium\b',('helium','amni','he')),'goose':(r'\bgoose\b',('goose',)),'python':(r'\bpython\b',('python','py')),'javascript':(r'\bjavascript\b|\bnode\.?js\b',('javascript','js')),'c':(r'(?<![\w+])C(?![\w+#])',('c',)),'c++':(r'\bC\+\+|\bcpp\b',('cpp','c++'))}
_CODE=re.compile(r'\b(?:write|script|code|program|implement|snippet|example)',re.I)
_GFX=re.compile(r'\bimport\s+(?:gfx|ui|webgl)\b|\b(?:gfx|ui)::')
def _p(k:str,d:str)->str:return os.path.expanduser(os.environ.get(k) or d)
def wants(text:str)->bool:return bool(_WANT.search(text or ''))
def reference()->str:return (Path(__file__).with_name('helium_ref.md')).read_text('utf-8').strip()
def _roots()->dict:return {'helium':str(Path(_p('AMI_HELIUM_ROOT','~/ai/amni-lang/helium')).resolve()),'goose':str(Path(_p('AMI_GOOSE_ROOT','~/ai/amni-lang/goose')).resolve()),'gold':str(Path(_p('AMI_GOLD_ROOT','~/ai/amni-lang/gold')).resolve())}
def kb_dir()->str:return _p('AMI_ATEX_DIR','~/.local/share/ami-atex/kb')
def _atex()->str:return shutil.which('atex') or os.path.expanduser('~/.local/bin/atex')
def _mcp(name:str,args:dict,t:float=7)->str:
    p=subprocess.Popen([_atex(),'serve','--atex-dir',kb_dir()],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    def rpc(m,w=True):
        p.stdin.write(json.dumps(m)+'\n');p.stdin.flush()
        return json.loads(p.stdout.readline()) if w and select.select([p.stdout],[],[],t)[0] else {}
    try:
        rpc({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'ami','version':'1'}}});rpc({'jsonrpc':'2.0','method':'notifications/initialized'},False)
        return ''.join(c.get('text','') for c in (rpc({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':name,'arguments':args}}).get('result') or {}).get('content') or [])
    finally:p.kill()
def docs(query:str,k:int=5)->str:
    try:t=_mcp('atex_search',{'query':str(query or '')[:200],'k':max(1,min(int(k or 5),7)),'max_chars':700})
    except Exception as e:return f'helium_docs failed: {type(e).__name__}: {str(e)[:200]}'
    return t[:5777] or 'No Helium, Gold or graphics docs matched. Try other keywords.'
def build_kb()->str:
    r=_roots();s=Path(_p('AMI_ATEX_SRC','~/.local/share/ami-atex/src'));shutil.rmtree(s,ignore_errors=True);shutil.rmtree(kb_dir(),ignore_errors=True)
    def cp(src,dst,pat='*'):
        d=s/dst;d.mkdir(parents=True,exist_ok=True)
        for f in sorted(Path(src).glob(pat)):
            if f.is_file():shutil.copy(f,d/f.name)
    h=Path(r['helium']);g=Path(r['gold'])
    cp(h,'helium','*.md');cp(h/'spec','helium/spec','*.md');cp(h/'hc'/'lib','helium','*.he');cp(h/'hc'/'lib'/'gfx','graphics/gfx');cp(h/'hc'/'apps'/'editor','examples','*.amni')
    cp(g,'gold','*.md');cp(g,'gold','llms.txt');cp(g/'primers','gold','*.md');cp(g/'codex','gold','*.amni');cp(g/'examples','gold','*.gold')
    (s/'examples').mkdir(parents=True,exist_ok=True)
    for i,f in enumerate(sorted(f for f in (h/'hc'/'test').rglob('*.amni') if f.stat().st_size<6144)[:300]):shutil.copy(f,s/'examples'/f'test_{i}_{f.name}')
    o=Path(r['goose']);cp(o/'docs','goose','*.md');cp(o,'goose','README.md')
    for i,f in enumerate(sorted(f for f in (o/'samples').glob('*.goose') if f.stat().st_size<9000)[:27]):shutil.copy(f,s/'goose'/f'sample_{i}_{f.name}')
    pr=Path(_p('AMI_HELIUM_PRIMER','~/ai/Language/helium-run/primer.md'))
    if pr.is_file():cp(pr.parent,'helium','primer.md')
    out=subprocess.run([_atex(),'init',str(s),'--atex-dir',kb_dir()],capture_output=True,text=True,timeout=170).stdout.strip()
    try:
        from amni.serve.kb_tools import seed as _seed;_seed()
    except Exception:pass
    return out
def _sandbox(d:str)->list:
    r=_roots();b=['bwrap','--unshare-all','--die-with-parent','--new-session','--ro-bind','/usr','/usr','--symlink','usr/bin','/bin','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--ro-bind','/etc','/etc']
    for k in ('helium','goose'):b+=['--ro-bind',r[k],r[k]]
    return b+['--tmpfs','/tmp','--bind',d,d,'--dev','/dev','--proc','/proc','--chdir',d,'--setenv','HOME',d,'--setenv','PATH','/usr/bin','--setenv','LANG','C.UTF-8']
def _argv(lang:str,f:str,code:str)->list:
    r=_roots();x=_EXT[lang]
    if x in ('.amni','.he'):return [r['helium']+'/build/hc']+(['check'] if _GFX.search(code) else [])+[f,'--offline']
    if x=='.goose':return [r['goose']+'/build/goose',f]
    if x=='.py':return ['python3',f]
    if x=='.js':return ['node',f]
    return ['sh','-c',f"{'gcc' if x=='.c' else 'g++'} -O1 -o prog {f} && ./prog"]
def run(code:str,lang:str='helium',args:str='')->str:
    lang=str(lang or 'helium').lower().strip()
    if lang not in _EXT:return json.dumps({'ok':False,'output':f'helium_run supports: {", ".join(sorted(_EXT))}'})
    if not shutil.which('bwrap'):return json.dumps({'ok':False,'output':'helium_run needs bwrap for its sandbox'})
    d=tempfile.mkdtemp(prefix='ami-he-')
    try:
        f=os.path.join(d,'prog'+_EXT[lang]);Path(f).write_text(str(code or ''),encoding='utf-8');a=_argv(lang,f,str(code or ''))
        try:q=subprocess.run(_sandbox(d)+['timeout','7']+a+(['--']+args.split()[:7] if args and _EXT[lang] in ('.amni','.he') else []),capture_output=True,timeout=12)
        except subprocess.TimeoutExpired:return json.dumps({'ok':False,'output':'timed out after 7 seconds'})
        o=q.stdout.decode('utf-8','ignore').strip();e=q.stderr.decode('utf-8','ignore').strip()
        return json.dumps({'ok':q.returncode==0,'exit':q.returncode,'lang':lang,'mode':'typecheck only (graphics need a window)' if a[1:2]==['check'] else 'ran','output':(o if q.returncode==0 else (e+'\n'+o).strip())[:1777]},ensure_ascii=False)
    finally:shutil.rmtree(d,ignore_errors=True)
def blocks(text:str,default:str='')->list:
    return [((l or default).lower(),c) for l,c in _BLOCK.findall(text or '') if (l or default).lower() in _EXT]
def _hc_files(text:str)->list:
    bad=[]
    for m in re.finditer(r'(?i)`?hc\b([^`\n]{0,120})',text or ''):
        skip=False
        for a in m.group(1).split():
            a=a.strip('.,;:()"\'')
            if skip:skip=False;continue
            if a in ('-o','--output'):skip=True;continue
            if not a or a.startswith('-'):continue
            if '.' in a and a.rsplit('.',1)[-1].lower() not in ('amni','he'):bad.append(a)
    return bad
def verify(text:str,question:str='')->str:
    bad=_hc_files(text)
    if bad:return 'It invents a Helium command: `hc` only builds and runs Helium source (`.amni` or `.he` files), for example `hc file.amni` or `hc build --web file.amni -o out.wasm`. It cannot run '+', '.join(bad)+'.'
    named=[n for n,(r,al) in _LANG.items() if re.search(r,question or '')]

    if not wants(question) and not (_CODE.search(question or '') and named):return ''
    if _BADCLAIM.search(text or '') and wants(question or text):return 'It invents a Helium or Gold command or toolchain. WebAssembly is `hc build --web file.amni -o out.wasm`. Gold is `gold build f.gold` and writes Helium, not wasm. Amni-Gen generates images and does not build WebAssembly.'
    if _BADCLI.search(text or '') and wants(question+text):return 'It uses commands or syntax that do not exist in Helium. The real commands are `hc file.amni`, `hc check file.amni` and `hc build file.amni -o out`, program arguments go after `--` and are read with args(); output is print(a, b); there is no println!, no let mut, no std::io.'
    have={l for l,_ in blocks(text,'helium' if wants(question) else '')}
    if _CODE.search(question or ''):
        miss=[n for n,(r,al) in _LANG.items() if re.search(r,question) and not have&set(al)]
        if miss:return f"It is missing a fenced code block for: {', '.join(miss)}. Label each block with its own language (```goose, ```python, ```c, ```cpp, ```helium); Goose is Anthony's Goose language, not Go."
    for l,c in blocks(text,'helium' if wants(question) else ''):
        r=json.loads(run(c,l))
        if not r['ok']:return f"The {l} code block failed: {r['output']}"
    return ''
if __name__=='__main__':print(build_kb() if sys.argv[1:2]==['build'] else docs(' '.join(sys.argv[1:])))
