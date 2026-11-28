import base64,fcntl,json,os,re,shutil,signal,subprocess,threading,time,urllib.error,urllib.request
from pathlib import Path
ROOT=Path(os.environ.get('AMNI_GEN_ROOT',os.path.expanduser('~/ai/Creative/Amni-Gen')))
LOCK=Path(os.environ.get('AMNI_GEN_LOCK',os.path.expanduser('~/.cache/amni-art/gpu.lock')))
UID=os.environ.get('AMNI_GEN_GPU_UID','20944b0c2d0d53ff')
NEED=float(os.environ.get('AMNI_GEN_NEED_GIB','7'))
PORT=int(os.environ.get('AMNI_GEN_SD_PORT','8777'))
IDLE=float(os.environ.get('AMNI_GEN_IDLE_S','77'))
_PCI_XT, _PCI_NO, _UID_XT='1002:747e','1002:7590','20944b0c2d0d53ff'
_BLOCK_RE=re.compile(r'(pussy|nsfw|xxx|porn|adult|explicit)',re.I)
_ST={'proc':None,'lock':None,'last':0.0,'timer':None,'mu':threading.RLock()}
def xt7800()->tuple:
    uid,pci=_UID_XT,_PCI_XT
    for p in Path('/sys/class/drm').glob('card*/device'):
        try:
            if 'PCI_ID=1002:747E' in (p/'uevent').read_text().upper().replace(' ',''):
                pci=_PCI_XT;uid=((p/'unique_id').read_text().strip() or _UID_XT);break
        except Exception:pass
    return uid,_vk_index(pci),pci
def _vk_index(pci:str)->str:
    want=pci.lower().split(':')[-1]
    try:
        out=subprocess.check_output(['vulkaninfo','--summary'],text=True,stderr=subprocess.STDOUT,timeout=20)
        n=-1
        for line in out.splitlines():
            m=re.match(r'\s*GPU(\d+):',line)
            if m:n=int(m.group(1))
            if n>=0 and re.search(r'deviceID\s*=\s*0x'+re.escape(want),line,re.I):return str(n)
    except Exception:pass
    return '1'
def xt_env()->dict:
    uid,vk,pci=xt7800()
    return {'GGML_VK_VISIBLE_DEVICES':vk,'ROCR_VISIBLE_DEVICES':uid if uid.startswith('GPU-') else 'GPU-'+uid}
def vram(uid:str='')->tuple:
    uid=uid or xt7800()[0]
    for p in Path('/sys/class/drm').glob('card*/device'):
        u=p/'unique_id'
        if u.is_file() and u.read_text().strip()==uid:
            tot=int((p/'mem_info_vram_total').read_text());used=int((p/'mem_info_vram_used').read_text());return tot/1024**3,used/1024**3,(tot-used)/1024**3
    return 0.0,0.0,0.0
def busy(uid:str='')->bool:return vram(uid or xt7800()[0])[2]<NEED
def _data()->Path:
    p=Path(os.environ.get('AMI_DATA',os.path.expanduser('~/.local/share/ami')));p.mkdir(parents=True,exist_ok=True);return p
MODE=['txt']
def _image_model()->str:
    v=(os.environ.get('AMNI_GEN_IMAGE_MODEL') or '').strip().lower()
    if v:return v
    return 'moss' if MODE[0]=='edit' else 'iris'
def _safe_lora_dir()->Path:
    safe=_data()/'loras-safe';safe.mkdir(parents=True,exist_ok=True)
    try:os.chmod(safe,0o700)
    except OSError:pass
    return safe
def _assets():
    root=Path(os.environ.get('AMNI_GEN_ROOT',str(ROOT)))
    srv=root/'bin'/'sdcpp-next'/'sd-server'
    alt=Path(os.path.expanduser('~/ai/Creative/Amni-Gen-iris-fix/bin/sdcpp-next/sd-server'))
    if not srv.is_file() and alt.is_file():srv=alt
    if not srv.is_file():raise FileNotFoundError('sd-server missing: '+str(srv))
    if _image_model()=='moss':
        moss=root/'models'/'moss'
        files={'--diffusion-model':moss/'MOSS-Image-SFT-Q8_0.gguf','--vae':moss/'vae'/'flux2-vae.safetensors','--llm':moss/'Qwen3.5-9B-Q4_K_M.gguf','--tokenizer':moss/'tokenizer'/'tokenizer.json'}
    else:
        files={'--diffusion-model':root/'models'/'diffusion_models'/'iris-3b'/'turbo-model.safetensors','--llm':root/'models'/'text_encoders'/'Qwen3VL-4B-Instruct-Q8_0.gguf'}
    miss=[k for k,f in files.items() if not Path(f).is_file()]
    if miss:raise FileNotFoundError('Amni-Gen image assets missing: '+', '.join(miss))
    return srv,files
def _model_up()->bool:
    try:
        j=_get(f'http://127.0.0.1:{PORT}/sdcpp/v1/capabilities')
        n=str(((j.get('model') or {}).get('name') or (j.get('model') or {}).get('path') or '')).lower()
        return ('moss' in n) if _image_model()=='moss' else ('iris' in n or 'turbo-model' in n)
    except Exception:
        return False
def _stop_wrong()->None:
    if not _alive() or _model_up():return
    try:out=subprocess.check_output(['ss','-lptn','sport','=',str(PORT)],text=True,timeout=5)
    except Exception:return
    for pid in {int(x) for x in re.findall(r'pid=(\d+)',out)}:
        try:cmd=open(f'/proc/{pid}/cmdline','rb').read()
        except Exception:continue
        if b'sd-server' not in cmd:continue
        try:
            os.kill(pid,signal.SIGTERM)
            for _ in range(17):
                try:os.kill(pid,0)
                except OSError:break
                time.sleep(0.2)
            else:
                os.kill(pid,signal.SIGKILL)
        except Exception:pass
def _unlock():
    f=_ST['lock']
    if f:
        try:fcntl.flock(f,fcntl.LOCK_UN);f.close()
        except Exception:pass
    _ST['lock']=None
def unload()->None:
    with _ST['mu']:
        p=_ST['proc']
        if p and p.poll() is None:
            try:p.send_signal(signal.SIGTERM);p.wait(timeout=10)
            except Exception:
                try:p.kill();p.wait(timeout=10)
                except Exception:pass
        _ST['proc']=None;_unlock()
def _kick_idle():
    _ST['last']=time.time()
    t=_ST['timer']
    if t:t.cancel()
    n=threading.Timer(IDLE,lambda: (time.time()-_ST['last']>=IDLE-0.1) and unload());n.daemon=True;n.start();_ST['timer']=n
def _gpu_lock(timeout:float=77):
    LOCK.parent.mkdir(parents=True,exist_ok=True);f=open(LOCK,'a');t0=time.time()
    while True:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);_ST['lock']=f;return
        except BlockingIOError:
            if time.time()-t0>=timeout:
                f.close();raise TimeoutError('the image GPU is busy; try again later')
            time.sleep(1)
def _alive()->bool:
    for path in (f'/sdapi/v1/sd-models',f'/sdcpp/v1/capabilities'):
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{PORT}'+path,timeout=2) as r:
                if r.status==200:return True
        except Exception:pass
    return False
def _log():
    p=_data()/'sd-server.log' if os.environ.get('AMNI_GEN_DEBUG')=='1' else None
    return open(p,'ab',buffering=0) if p else subprocess.DEVNULL
def _ensure():
    with _ST['mu']:
        p=_ST['proc']
        if _alive() and _model_up() and vram()[1]>=1.7:_kick_idle();return
        _stop_wrong()
        if p:unload()
        if busy():raise TimeoutError('the image GPU is busy; try again later')
        srv,files=_assets();_gpu_lock()
        env={**os.environ,**xt_env()}
        if _image_model()=='moss':_loras();cmd_lora=['--lora-model-dir',str(_safe_lora_dir())]
        else:cmd_lora=[]
        cmd=[str(srv),'--listen-ip','127.0.0.1','--listen-port',str(PORT)]+[x for k,f in files.items() for x in (k,str(f))]+cmd_lora+['--backend','vulkan0','--flash-attn','off,diffusion=on','--eager-load','--sampling-method','euler','--rng','cpu','--cfg-scale','1','--steps','4','-W','1024','-H','1024','--params-backend','te=cpu']
        out=_log();_ST['proc']=subprocess.Popen(cmd,cwd=str(srv.parent),env=env,stdout=out,stderr=subprocess.STDOUT if out is not subprocess.DEVNULL else subprocess.DEVNULL)
        t0=time.time();base=vram()[1]
        while time.time()-t0<420:
            if _ST['proc'].poll() is not None:
                rc=_ST['proc'].returncode;unload();raise RuntimeError(f'sd-server exited {rc}')
            if _alive() and vram()[1]>=base+1.7:_kick_idle();return
            time.sleep(0.4)
        unload();raise RuntimeError('sd-server did not become ready')
def _get(url:str,timeout:int=30)->dict:
    with urllib.request.urlopen(url,timeout=timeout) as r:return json.loads(r.read().decode())
def _post(url:str,body:dict,timeout:int=60)->dict:
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as r:return json.loads(r.read() or b'null')
def _via_http(url:str,prompt:str,negative:str,width:int,height:int,steps:int)->bytes:
    body={'prompt':prompt,'negative':negative or 'blurry, low quality, bad anatomy, deformed','width':width,'height':height,'steps':steps,'guidance':1,'backend':'moss','seed':-1,'save_images':False,'wire_format':'png','loras':[]}
    req=urllib.request.Request(url+'/generate',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=1800) as r:
        buf=b''
        while True:
            chunk=r.read(256)
            if not chunk:break
            buf+=chunk
            while b'\n\n' in buf:
                ev,buf=buf.split(b'\n\n',1);line=ev.decode('utf-8','replace').strip()
                if not line.startswith('data:'):continue
                msg=json.loads(line[5:].strip())
                if msg.get('type')=='done':
                    b64=msg.get('image') or (msg.get('images') or [None])[0]
                    if not b64:raise RuntimeError('Amni-Gen returned no image')
                    return base64.b64decode(b64)
                if msg.get('type') in ('error','cancelled'):raise RuntimeError(msg.get('message') or msg['type'])
    raise RuntimeError('Amni-Gen stream ended without an image')
def _loras()->list:
    if _image_model()!='moss':return []
    name='moss_image_sft_4step_v2.0.safetensors'
    if _BLOCK_RE.search(name):return []
    src=ROOT/'models'/'moss'/'loras'/name
    if not src.is_file() or src.is_symlink():
        try:src=src.resolve() if src.exists() else src
        except Exception:return []
    if (not src.is_file()) or src.is_symlink() or _BLOCK_RE.search(src.name) or 'pussy' in src.name.lower() or 'nsfw' in src.name.lower():return []
    dest=_safe_lora_dir()/name
    if dest.is_symlink() or (dest.exists() and dest.stat().st_size!=src.stat().st_size):
        try:dest.unlink()
        except OSError:pass
    if not dest.is_file():
        try:os.link(src,dest)
        except OSError:shutil.copy2(src,dest)
    if dest.is_symlink() or _BLOCK_RE.search(dest.name):return []
    return [{'path':name,'multiplier':1.0}]
def _b64(raw:bytes)->str:return base64.b64encode(raw).decode()
def _wait_job(body:dict)->bytes:
    last=None
    for i in range(7):
        try:
            jid=_post(f'http://127.0.0.1:{PORT}/sdcpp/v1/img_gen',body)['id'];t0=time.time()
            while time.time()-t0<1800:
                j=_get(f'http://127.0.0.1:{PORT}/sdcpp/v1/jobs/{jid}')
                st=j.get('status')
                if st=='completed':
                    imgs=(j.get('result') or {}).get('images') or []
                    if not imgs:raise RuntimeError('sd-server returned no image')
                    return base64.b64decode(imgs[0]['b64_json'])
                if st=='failed':raise RuntimeError(str((j.get('error') or {}).get('message') or 'generation failed'))
                if st=='cancelled':raise RuntimeError('cancelled')
                time.sleep(0.4)
            raise RuntimeError('generation timed out')
        except urllib.error.HTTPError as e:
            last=e
            if e.code in (400,502,503) and i<6:time.sleep(1+i);continue
            raise
    raise last or RuntimeError('image gen is offline right now')
def _via_sd(prompt:str,negative:str,width:int,height:int,steps:int,init=None)->bytes:
    W,H=max(64,int(width)//16*16),max(64,int(height)//16*16)
    body={'prompt':prompt,'negative_prompt':negative or '','width':W,'height':H,'seed':-1,'batch_count':1,'sample_params':{'sample_method':'euler','sample_steps':int(steps),'guidance':{'txt_cfg':1},'scheduler':'simple'},'lora':_loras(),'preview':'none','output_format':'png'}
    last=None
    tries=[]
    if init:
        b=_b64(init)
        tries.append({**body,'init_image':b,'strength':0.35})
        tries.append({**body,'ref_images':[b],'strength':0.35})
    else:tries.append(body)
    try:
        for i,bd in enumerate(tries):
            try:return _wait_job(bd)
            except Exception as e:
                last=e
                if i+1<len(tries):continue
                if init:raise
        if init:raise last or RuntimeError('image edit failed')
        req=urllib.request.Request(f'http://127.0.0.1:{PORT}/sdapi/v1/txt2img',data=json.dumps({'prompt':prompt,'negative_prompt':negative or '','steps':int(steps),'cfg_scale':1,'width':W,'height':H,'seed':42,'sampler_name':'euler','batch_size':1,'n_iter':1,'lora':_loras()}).encode(),headers={'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=1800) as r:data=json.loads(r.read().decode())
        except urllib.error.HTTPError:
            raise RuntimeError('image gen is offline right now') from last
        imgs=data.get('images') or []
        if not imgs:raise RuntimeError('sd-server returned no image')
        return base64.b64decode(imgs[0])
    finally:_kick_idle()
def generate(prompt:str,negative:str='',width:int=1024,height:int=1024,steps:int=4,wait:float=77,init=None)->bytes:
    MODE[0]='edit' if init else 'txt'
    url=(os.environ.get('AMNI_GEN_URL') or '').rstrip('/')
    if url:return _via_http(url,prompt,negative,width,height,steps)
    t0=time.time()
    while busy():
        if time.time()-t0>=wait:raise TimeoutError('the image GPU is busy; try again later')
        time.sleep(7)
    _ensure();return _via_sd(prompt,negative,width,height,steps,init=init)
