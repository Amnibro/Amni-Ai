import json,os,re,socket,subprocess,urllib.parse
import requests
def _props(port:int)->dict:
    try:r=requests.get(f'http://127.0.0.1:{port}/props',timeout=3).json();return {'model_file':os.path.basename(str(r.get('model_path') or '')),'context_tokens':(r.get('default_generation_settings') or {}).get('n_ctx'),'vision':bool((r.get('modalities') or {}).get('vision'))}
    except Exception:return {'status':'not running'}
def _port(url:str,default:int)->int:
    try:
        u=url if '://' in (url or '') else ('http://'+url if url else '');p=urllib.parse.urlparse(u or f'http://127.0.0.1:{default}')
        return int(p.port or default)
    except Exception:return default
def _gpu()->dict:
    c=os.environ.get('AMI_GPU_CARD','card1');d=f'/sys/class/drm/{c}/device'
    try:
        mb=lambda k:round(int(open(f'{d}/{k}').read())/2**30,2);slot=os.path.basename(os.path.realpath(d))
        n=re.sub(r'^.*?: ','',subprocess.run(['lspci','-s',slot],capture_output=True,text=True,timeout=5).stdout.strip()) or 'unknown'
        return {'name':n,'vram_total_gib':mb('mem_info_vram_total'),'vram_used_gib':mb('mem_info_vram_used')}
    except Exception:return {'status':'unavailable'}
def info()->str:
    cpu=next((l.split(':',1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')),'');ram=next((int(l.split()[1]) for l in open('/proc/meminfo') if l.startswith('MemTotal')),0)
    lm=_port(os.environ.get('AMNI_GGUF_URL') or '',8797);vis=_port(os.environ.get('AMI_VISION_URL') or 'http://127.0.0.1:8798',8798)
    return json.dumps({'runs':'locally on this computer, not in the cloud','host':'local','os':os.uname().sysname+' '+os.uname().release,'cpu':cpu,'ram_gib':round(ram/2**20),'gpu':_gpu(),'language_model':{'name':os.environ.get('AMI_MODEL_NAME') or _props(lm).get('model_file') or 'local language model','engine':os.environ.get('AMI_ENGINE') or 'llama.cpp (Vulkan)',**_props(lm)},'vision_model':{'name':os.environ.get('AMI_VISION_NAME') or 'Qwen2.5-VL 3B (Q4_K_M)','engine':os.environ.get('AMI_VISION_ENGINE') or 'llama.cpp (Vulkan)',**_props(vis)},'ocr':'Tesseract','measured_decode_speed_tokens_per_second':os.environ.get('AMI_DECODE_TPS') or 'about 33'},ensure_ascii=False)
