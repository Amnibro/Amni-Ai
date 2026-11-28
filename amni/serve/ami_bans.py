import hashlib,json,os,re,sys,threading,time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
_TZ=ZoneInfo('America/New_York');_LK=threading.Lock()
def root()->Path:
    p=Path(os.environ.get('AMI_DATA',os.path.expanduser('~/.local/share/ami')));p.mkdir(parents=True,exist_ok=True);os.chmod(p,0o700);return p
def _bp()->Path:return root()/'bans.json'
def _ap()->Path:return root()/'ban-audit.log'
def evidence_root()->Path:
    p=root()/'ban-evidence';p.mkdir(parents=True,exist_ok=True);os.chmod(p,0o700);return p
def _now()->str:return datetime.now(_TZ).strftime('%Y-%m-%d %H:%M:%S %Z')
def record(user_id:str,reason:str,prompt:str='',user:str='',channel:str='',message_id='',attachment=None)->Path:
    uid=re.sub(r'[^\w.-]+','_',str(user_id or 'unknown'))[:40] or 'unknown'
    mid=re.sub(r'[^\w.-]+','_',str(message_id if message_id is not None and message_id!='' else '0'))[:40] or '0'
    d=evidence_root()/f'{int(time.time()*1000)}-{uid}-{mid}'
    d.mkdir(parents=True,exist_ok=True);os.chmod(d,0o700)
    meta={'user_id':str(user_id or ''),'username':str(user or ''),'channel':str(channel or ''),'message_id':'' if message_id is None else message_id,'timestamp':_now(),'prompt':str(prompt or ''),'reason':str(reason or '')}
    mp=d/'meta.json';mp.write_text(json.dumps(meta,ensure_ascii=False)+chr(10),'utf-8');os.chmod(mp,0o600)
    if attachment:
        kind='.bin'
        if attachment[:8]==b'\x89PNG\r\n\x1a\n':kind='.png'
        elif attachment[:3]==b'\xff\xd8\xff':kind='.jpg'
        elif attachment[:6] in (b'GIF87a',b'GIF89a'):kind='.gif'
        elif attachment[:4]==b'RIFF' and attachment[8:12]==b'WEBP':kind='.webp'
        ip=d/('input'+kind);ip.write_bytes(attachment);os.chmod(ip,0o600)
    return d
def _load()->dict:
    p=_bp()
    if not p.is_file():return {'bans':[]}
    try:d=json.loads(p.read_text('utf-8'))
    except Exception:return {'bans':[]}
    return d if isinstance(d,dict) and isinstance(d.get('bans'),list) else {'bans':[]}
def _save(d:dict)->None:
    p=_bp();t=p.with_suffix('.json.tmp');t.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf-8');os.chmod(t,0o600);t.replace(p);os.chmod(p,0o600)
def _audit(line:str)->None:
    p=_ap();ex=p.is_file()
    with open(p,'a',encoding='utf-8') as f:f.write(line.rstrip('\n')+'\n')
    if not ex:os.chmod(p,0o600)
def blocked(user_id:str)->bool:
    u=str(user_id or '').strip()
    if not u:return False
    with _LK:return any(str(b.get('user_id'))==u for b in _load()['bans'])
def ban(user_id:str,reason:str,prompt:str='',user:str='',channel:str='',message_id='',attachment=None)->dict:
    u=str(user_id or '').strip()
    if not u:raise ValueError('user_id required')
    sha=hashlib.sha256((prompt or '').encode('utf-8')).hexdigest()
    rec={'user_id':u,'at':_now(),'reason':str(reason or 'minor'),'prompt_sha256':sha,'user':str(user or '')}
    with _LK:
        d=_load()
        existed=next((b for b in d['bans'] if str(b.get('user_id'))==u),None)
        if not existed:
            d['bans'].append(rec);_save(d)
            safe=(prompt or '').replace('\t',' ').replace('\n',' ')[:2000]
            _audit(f"{rec['at']}\tban\t{u}\t{rec['user']}\t{rec['reason']}\t{sha}\t{safe}")
        else:
            rec=existed
    record(u,rec.get('reason') or reason,prompt,user,channel,message_id,attachment)
    return rec
def unban(user_id:str)->bool:
    u=str(user_id or '').strip()
    with _LK:
        d=_load();n=len(d['bans']);d['bans']=[b for b in d['bans'] if str(b.get('user_id'))!=u]
        if len(d['bans'])==n:return False
        _save(d);_audit(f"{_now()}\tunban\t{u}\t\t\t\t")
    return True
def listing()->list:
    with _LK:return list(_load()['bans'])
def main(argv=None)->int:
    a=list(sys.argv[1:] if argv is None else argv);use='usage: ami-ban list\n       ami-ban unban <haven_user_id>'
    if not a or a[0] in ('-h','--help'):print(use);return 0 if a else 2
    if a[0]=='list':
        rows=listing()
        if not rows:print('No Ami bans.');return 0
        for b in rows:print(f"{b.get('user_id')}\t{b.get('at')}\t{b.get('reason')}\t{b.get('user') or '-'}\t{str(b.get('prompt_sha256') or '')[:12]}")
        return 0
    if a[0]=='unban':
        if len(a)<2:print(use);return 2
        print(f'Unbanned {a[1]}' if unban(a[1]) else f'No ban for {a[1]}');return 0
    print(use);return 2
if __name__=='__main__':raise SystemExit(main())
