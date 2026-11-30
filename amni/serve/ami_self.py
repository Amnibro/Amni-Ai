import json,os,re,socket,subprocess,urllib.parse
from pathlib import Path
import requests
_GPU={0x747e:'AMD Radeon RX 7800 XT',0x7590:'AMD Radeon RX 9060 XT'}
def _props(port:int)->dict:
    try:r=requests.get(f'http://127.0.0.1:{port}/props',timeout=3).json();return {'model_file':os.path.basename(str(r.get('model_path') or '')),'context_tokens':(r.get('default_generation_settings') or {}).get('n_ctx'),'vision':bool((r.get('modalities') or {}).get('vision'))}
    except Exception:return {'status':'not running'}
def _port(url:str,default:int)->int:
    try:
        u=url if '://' in (url or '') else ('http://'+url if url else '');p=urllib.parse.urlparse(u or f'http://127.0.0.1:{default}')
        return int(p.port or default)
    except Exception:return default
def pretty(path:str)->str:
    n=re.sub(r'\.(?:gguf|ggml)$','',os.path.basename(str(path or '')),flags=re.I)
    m=re.search(r'(?i)[_-]mtp$',n);mtp=' MTP' if m else '';n=n[:m.start()] if m else n
    q=re.search(r'[_-]([Qq]\d(?:[_-]\d+)?)$',n)
    quant=' ('+q.group(1).replace('-','_')+')' if q else '';n=n[:q.start()] if q else n
    return re.sub(r'[_-]+',' ',n).strip()+quant+mtp
def _one(c:Path)->dict:
    d=c/'device'
    try:
        mb=lambda k:round(int((d/k).read_text())/2**30,2);slot=os.path.basename(os.path.realpath(d));did=int((d/'device').read_text().strip(),16)
        raw=re.sub(r'^.*?: ','',subprocess.run(['lspci','-s',slot],capture_output=True,text=True,timeout=5).stdout.strip()) or 'unknown'
        if re.search(r'(?i)610M|Granite Ridge|Raphael',raw) and did not in _GPU:return {}
        return {'name':_GPU.get(did) or raw,'vram_total_gib':mb('mem_info_vram_total'),'vram_used_gib':mb('mem_info_vram_used'),'card':c.name}
    except Exception:return {}
def _gpus()->list:
    r=Path('/sys/class/drm')
    return [g for g in (_one(c) for c in sorted(r.glob('card[0-9]')) if c.is_dir()) if g]
def _gpu()->dict:
    gs=_gpus()
    if not gs:return {'status':'unavailable'}
    want=os.environ.get('AMI_GPU_CARD','')
    prim=next((g for g in gs if '7800' in g['name']),None) or next((g for g in gs if g.get('card')==want),None) or gs[0]
    rest=[g for g in gs if g['card']!=prim['card']]
    return {**prim,**({'other_gpus':rest} if rest else {})}
def model()->dict:
    lm=_port(os.environ.get('AMNI_GGUF_URL') or '',8797);p=_props(lm);fn=p.get('model_file') or ''
    return {'name':pretty(fn) or os.environ.get('AMI_MODEL_NAME') or 'local language model','engine':os.environ.get('AMI_ENGINE') or 'llama.cpp (Vulkan)',**p}
def info()->str:
    cpu=next((l.split(':',1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')),'');ram=next((int(l.split()[1]) for l in open('/proc/meminfo') if l.startswith('MemTotal')),0)
    vis=_port(os.environ.get('AMI_VISION_URL') or 'http://127.0.0.1:8798',8798)
    return json.dumps({'runs':'locally on this computer, not in the cloud','host':'local','os':os.uname().sysname+' '+os.uname().release,'cpu':cpu,'ram_gib':round(ram/2**20),'gpu':_gpu(),'language_model':model(),'vision_model':{'name':os.environ.get('AMI_VISION_NAME') or 'Qwen2.5-VL 3B (Q4_K_M)','engine':os.environ.get('AMI_VISION_ENGINE') or 'llama.cpp (Vulkan)',**_props(vis)},'ocr':'Tesseract','measured_decode_speed_tokens_per_second':os.environ.get('AMI_DECODE_TPS') or 'about 33'},ensure_ascii=False)
