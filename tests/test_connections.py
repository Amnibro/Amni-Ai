import asyncio,json,os,socket,stat,tempfile,threading,time,unittest,http.server
from pathlib import Path
import requests,socketio,uvicorn
from fastapi import FastAPI
SECRET_TG='7654321:AAFAKE-telegram-token-xyz';SECRET_DC='FAKE.discord.token.value';SECRET_PW='hunter7-fake-pass'
TMP=tempfile.mkdtemp(prefix='amni-conn-test-')
os.environ.update({'AMNI_CONN_HOME':TMP,'AMNI_CONN_KEYRING':'0'})
from amni.serve import connections as cn
def port():
    s=socket.socket();s.bind(('127.0.0.1',0));p=s.getsockname()[1];s.close();return p
def serve(app):
    p=port();srv=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=p,log_level='critical'));threading.Thread(target=srv.run,daemon=True).start()
    for _ in range(77):
        try:socket.create_connection(('127.0.0.1',p),0.2).close();break
        except OSError:time.sleep(0.1)
    return p,srv
class Fake(http.server.BaseHTTPRequestHandler):
    sent=[];updates=[];dm=[]
    def log_message(s,*a):pass
    def out(s,d,c=200):
        b=json.dumps(d).encode();s.send_response(c);s.send_header('Content-Type','application/json');s.send_header('Content-Length',str(len(b)));s.end_headers();s.wfile.write(b)
    def body(s):n=int(s.headers.get('Content-Length') or 0);return json.loads(s.rfile.read(n) or b'{}')
    def do_GET(s):
        a=s.headers.get('Authorization','')
        if s.path.startswith('/discord'):
            if a!='Bot '+SECRET_DC:return s.out({'message':'401: Unauthorized'},401)
            p=s.path[len('/discord'):]
            if p=='/users/@me':return s.out({'id':'777','username':'AmniBot'})
            if p=='/users/@me/guilds':return s.out([{'id':'g1','name':'Home'}])
            if p=='/guilds/g1/channels':return s.out([{'id':'c1','name':'general','type':0},{'id':'c2','name':'voice','type':2},{'id':'c3','name':'bots','type':0}])
            if p=='/applications/@me':return s.out({'flags':0})
        s.out({'message':'nf'},404)
    def do_POST(s):
        b=s.body();p=s.path
        if p.startswith('/discord'):
            if s.headers.get('Authorization')!='Bot '+SECRET_DC:return s.out({},401)
            Fake.sent.append(('discord',p,b));return s.out({'id':'1'})
        if p=='/v1/chat/completions':return s.out({'choices':[{'message':{'content':'Hello from the local model!'}}]})
        if p=='/v1/models':return s.out({'data':[]})
        if p.startswith('/bot'):
            if SECRET_TG not in p:return s.out({'ok':False,'description':'Unauthorized'},401)
            m=p.rsplit('/',1)[1]
            if m=='getMe':return s.out({'ok':True,'result':{'id':555,'username':'amni_test_bot','is_bot':True}})
            if m=='getUpdates':
                u=[x for x in Fake.updates if x['update_id']>=(b.get('offset') or 0)]
                if not u and b.get('timeout'):time.sleep(1)
                return s.out({'ok':True,'result':u})
            if m=='sendMessage':Fake.sent.append(('telegram',m,b));return s.out({'ok':True,'result':{'message_id':9}})
        s.out({'ok':False},404)
    do_PUT=do_GET
def tg_update(i,text,chat=42,typ='private',uid=7):return {'update_id':i,'message':{'message_id':i,'text':text,'chat':{'id':chat,'type':typ,'first_name':'Pat','title':'Friends' if typ!='private' else None},'from':{'id':uid,'first_name':'Pat','is_bot':False}}}
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.fp=port();c.fs=http.server.ThreadingHTTPServer(('127.0.0.1',c.fp),Fake);threading.Thread(target=c.fs.serve_forever,daemon=True).start()
        os.environ['AMNI_TELEGRAM_API']=f'http://127.0.0.1:{c.fp}';os.environ['AMNI_DISCORD_API']=f'http://127.0.0.1:{c.fp}/discord'
        c.ap,c.srv=serve(cn.app());c.u=f'http://127.0.0.1:{c.ap}'
    @classmethod
    def tearDownClass(c):
        for x in cn.ST.conns():cn.stop(x['id'])
        c.srv.should_exit=True;c.fs.shutdown()
    def post(s,p,b=None):return requests.post(s.u+p,json=b or {},headers={'Origin':s.u},timeout=27)
    def setUp(s):Fake.sent.clear();Fake.updates.clear()
class Api(Base):
    def test_kinds_and_roadmap(s):
        k={x['kind']:x for x in requests.get(s.u+'/api/conn/kinds').json()['kinds']}
        s.assertTrue({'haven','discord','telegram','slack','whatsapp','signal','matrix','email'}<=set(k))
        s.assertEqual([x for x in k if k[x]['status']=='ready'],['haven','discord','telegram'])
        s.assertTrue(all(any(f['secret'] for f in k[x]['fields']) for x in ('discord','telegram')));s.assertTrue(k['telegram']['links'])
    def test_local_only(s):
        s.assertEqual(requests.get(s.u+'/api/conn/list',headers={'Host':'evil.example.com'}).status_code,403)
        s.assertEqual(requests.post(s.u+'/api/conn/test',json={},headers={'Origin':'http://evil.example.com'}).status_code,403)
        s.assertEqual(requests.get(s.u+'/connections').status_code,200)
    def test_telegram_test_button(s):
        Fake.updates+=[tg_update(1,'hi'),tg_update(2,'yo',-100,'group')]
        r=s.post('/api/conn/test',{'kind':'telegram','secrets':{'token':SECRET_TG}}).json()
        s.assertTrue(r['ok'],r);s.assertEqual(r['channel_count'],2);s.assertIn('@amni_test_bot',r['message']);s.assertIn('Friends',json.dumps(r['channels']))
        bad=s.post('/api/conn/test',{'kind':'telegram','secrets':{'token':'999:WRONG'}}).json()
        s.assertFalse(bad['ok']);s.assertIn('rejected the sign-in',bad['message']);s.assertNotIn('WRONG',bad['message'])
    def test_discord_test_button(s):
        r=s.post('/api/conn/test',{'kind':'discord','secrets':{'token':SECRET_DC}}).json()
        s.assertTrue(r['ok'],r);s.assertEqual(r['channel_count'],2);s.assertIn('Message Content Intent',r['message']);s.assertIn('client_id=777',r['invite'])
        s.assertFalse(s.post('/api/conn/test',{'kind':'discord','secrets':{'token':'nope'}}).json()['ok'])
        s.assertFalse(s.post('/api/conn/test',{'kind':'discord'}).json()['ok'])
    def test_roadmap_test_is_plain(s):
        r=s.post('/api/conn/test',{'kind':'slack'}).json();s.assertFalse(r['ok']);s.assertIn('roadmap',r['message'])
    def test_unreachable_plain(s):
        r=s.post('/api/conn/test',{'kind':'haven','fields':{'url':f'http://127.0.0.1:{port()}','username':'a'},'secrets':{'password':SECRET_PW}}).json()
        s.assertFalse(r['ok']);s.assertIn("Couldn't reach",r['message']);s.assertNotIn(SECRET_PW,r['message'])
    def test_models_detect(s):
        r=s.post('/api/conn/models',{'url':s.u.replace(str(s.ap),str(s.fp))}).json();s.assertIn('ok',r)
        s.assertFalse(s.post('/api/conn/models',{'url':'file:///etc/passwd'}).json()['ok'])
class Secrets(Base):
    def test_store_never_leaks(s):
        r=s.post('/api/conn/save',{'kind':'telegram','name':'T','secrets':{'token':SECRET_TG},'channels':[{'id':'42','name':'Pat'}]}).json()
        i=r['id'];s.assertTrue(r['has_secret']['token']);blob=json.dumps(r)+requests.get(s.u+'/api/conn/list').text
        s.assertNotIn(SECRET_TG,blob);s.assertNotIn(SECRET_TG,(Path(TMP)/'connections.json').read_text())
        sf=Path(TMP)/'secrets.json';s.assertEqual(stat.S_IMODE(sf.stat().st_mode),0o600);s.assertEqual(stat.S_IMODE((Path(TMP)/'connections.json').stat().st_mode),0o600)
        r2=s.post('/api/conn/save',{'id':i,'kind':'telegram','name':'T2','secrets':{'token':''}}).json();s.assertEqual(r2['name'],'T2');s.assertTrue(r2['has_secret']['token'])
        t=s.post('/api/conn/test',{'id':i,'kind':'telegram'}).json();s.assertTrue(t['ok'],t)
        s.assertEqual(s.post(f'/api/conn/{i}/delete').json(),{'ok':True});s.assertNotIn(SECRET_TG,sf.read_text())
    def test_path_safe_id(s):
        r=s.post('/api/conn/save',{'id':'../../evil','kind':'telegram','secrets':{'token':SECRET_TG}}).json();s.assertRegex(r['id'],'^[0-9a-f]{8}$');s.post(f"/api/conn/{r['id']}/delete")
class Runner(Base):
    def wait(s,i,pred,t=27):
        for _ in range(int(t*4)):
            c=[x for x in requests.get(s.u+'/api/conn/list').json()['connections'] if x['id']==i][0]
            if pred(c['status']):return c['status']
            time.sleep(0.25)
        s.fail(f'timeout {c["status"]}')
    def mk(s,**k):return s.post('/api/conn/save',{'kind':'telegram','name':'run','secrets':{'token':SECRET_TG},'model_url':f'http://127.0.0.1:{s.fp}','channels':[],'cooldown':1,**k}).json()['id']
    def test_practice_mode_posts_nothing(s):
        Fake.updates+=[tg_update(1,'hello bot'),tg_update(2,'hi @amni_test_bot how are you',-100,'group')]
        i=s.mk(dry_run=True,persona_name='Rex');s.post(f'/api/conn/{i}/start')
        st=s.wait(i,lambda x:x['handled']>=1 and x['state']=='running');s.assertIn('Practice mode',st['detail']);time.sleep(1.5)
        s.assertEqual([x for x in Fake.sent if x[0]=='telegram'],[])
        lg=requests.get(s.u+f'/api/conn/{i}/log').json()['log'];s.assertIn('practice_reply_not_sent',lg);s.assertNotIn(SECRET_TG,lg)
        out=s.post(f'/api/conn/{i}/stop').json();s.assertEqual(out['status']['state'],'stopped');s.post(f'/api/conn/{i}/delete')
    def test_live_mode_replies_per_rules(s):
        Fake.updates+=[tg_update(1,'hello bot'),tg_update(2,'random group chatter',-100,'group'),tg_update(3,'hey @amni_test_bot you there',-100,'group',8)]
        i=s.mk(dry_run=False,channels=[{'id':'-100','name':'Friends'}]);s.post(f'/api/conn/{i}/start')
        s.wait(i,lambda x:x['handled']>=2);time.sleep(1.5);sent=[x[2] for x in Fake.sent if x[0]=='telegram']
        s.assertEqual(sorted(x['chat_id'] for x in sent),[-100,42]);s.assertTrue(all(x['text']=='Hello from the local model!' for x in sent));s.assertEqual(len(sent),2)
        s.post(f'/api/conn/{i}/delete')
    def test_crash_is_plain(s):
        i=s.mk(dry_run=True);c=cn.ST.get(i);cn.ST.setsec(i,'token','9:BAD');s.post(f'/api/conn/{i}/start')
        st=s.wait(i,lambda x:x['state']=='error');s.assertIn('rejected the sign-in',st['detail']);s.assertNotIn('BAD',st['detail']);s.post(f'/api/conn/{i}/delete')
class Frames(unittest.TestCase):
    def test_discord_frame(s):
        a=cn.KINDS['discord'];m={'id':'1','channel_id':'c1','guild_id':'g','content':'<@777> hi there','author':{'id':'9','username':'pat'},'mentions':[{'id':'777'}]}
        f=a.frame(m,'777');s.assertTrue(f['addressed']);s.assertEqual(f['text'],'hi there')
        s.assertFalse(a.frame({**m,'content':'plain','mentions':[]},'777')['addressed']);s.assertTrue(a.frame({**m,'guild_id':None,'content':'dm','mentions':[]},'777')['dm'])
        s.assertIsNone(a.frame({**m,'author':{'id':'5','bot':True}},'777'));s.assertTrue(a.frame({**m,'mentions':[],'content':'x','referenced_message':{'author':{'id':'777'}}},'777')['addressed'])
    def test_chunk(s):
        s.assertTrue(all(len(c)<=1900 for c in cn.chunk('word '*1000,1900)));s.assertEqual(cn.chunk('',9),[])
def fake_haven():
    sio=socketio.AsyncServer(async_mode='asgi',cors_allowed_origins='*');api=FastAPI()
    @api.post('/api/auth/login')
    async def login(b:dict):return {'token':'T0K'} if b.get('password')==SECRET_PW else __import__('fastapi').responses.JSONResponse({'error':'Invalid credentials'},401)
    @sio.event
    async def connect(sid,env,auth):
        if (auth or {}).get('token')!='T0K':raise ConnectionRefusedError('bad token')
        asyncio.get_event_loop().call_later(0.2,lambda:asyncio.ensure_future(sio.emit('session-info',{'id':5,'username':'RexBot'},to=sid)))
    @sio.on('get-channels')
    async def gc(sid):await sio.emit('channels-list',[{'code':'gen','name':'general'},{'code':'bots','name':'bots'},{'code':'dm1','name':'Pat','is_dm':True}],to=sid)
    return socketio.ASGIApp(sio,other_asgi_app=api)
class Haven(Base):
    @classmethod
    def setUpClass(c):
        super().setUpClass();c.hp,c.hs=serve(fake_haven());c.hurl=f'http://127.0.0.1:{c.hp}'
    @classmethod
    def tearDownClass(c):c.hs.should_exit=True;super().tearDownClass()
    def test_haven_test_button(s):
        r=s.post('/api/conn/test',{'kind':'haven','fields':{'url':s.hurl,'username':'rex'},'secrets':{'password':SECRET_PW}}).json()
        s.assertTrue(r['ok'],r);s.assertEqual(r['channel_count'],2);s.assertIn('Connected',r['message']);s.assertIn('2 channels',r['message'])
        b=s.post('/api/conn/test',{'kind':'haven','fields':{'url':s.hurl,'username':'rex'},'secrets':{'password':'wrong-pass'}}).json()
        s.assertFalse(b['ok']);s.assertIn('rejected the sign-in',b['message']);s.assertNotIn('wrong-pass',b['message'])
    def test_haven_connection_runs_existing_client_in_practice_mode(s):
        i=s.post('/api/conn/save',{'kind':'haven','name':'hv','fields':{'url':s.hurl,'username':'rex'},'secrets':{'password':SECRET_PW},'persona_name':'Rex','dry_run':True,'channels':[{'id':'gen','name':'#general'}]}).json()['id'];s.post(f'/api/conn/{i}/start')
        for _ in range(77):
            st=requests.get(s.u+'/api/conn/list').json()['connections'][-1]['status']
            if st['state']=='running':break
            time.sleep(0.4)
        s.assertEqual(st['state'],'running',st);s.assertIn('Practice mode: Connected',st['detail']);s.assertIn('1 channels',st['detail'])
        lg=requests.get(s.u+f'/api/conn/{i}/log').json()['log'];s.assertIn('Rex angel listening as RexBot',lg);s.assertNotIn(SECRET_PW,lg)
        s.post(f'/api/conn/{i}/delete')
if __name__=='__main__':unittest.main()
