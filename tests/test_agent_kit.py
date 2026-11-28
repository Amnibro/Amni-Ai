import json,os,tempfile,time,unittest
from amni.serve import agent_learn as al,agent_loop as lp,agent_timers as tm,agent_web as wb,havoc_agent as hx,havoc_play as hp
class H:
    def __init__(s,replies):s.posted=[];s.replies=replies;s.cv=__import__('threading').Condition();s.box={};s.chans=[{'name':'bots','code':'bots'}];s.me={'id':1,'username':'Adam'}
    def channel(s,name):return s.chans[0]
    def post(s,ch,text,reply_to=None,image=None):s.posted.append({'ch':ch,'text':text,'reply_to':reply_to});return {'ok':True,'message_id':len(s.posted)}
    def wait_from(s,ch,user,reply_to=None,t=10):return {'username':'havoc','content':s.replies.get(s.posted[-1]['text'],'')}
    def read(s,ch,limit=17):return [{'id':1,'user':'Ami','text':'peer'},{'id':2,'user':'havoc','text':'You won 7 coins'}]
def chat_of(steps,seen=None):
    it=iter(steps)
    def chat(msgs,sch,mx=277):
        seen is not None and seen.append([dict(m) for m in msgs]);return json.dumps(next(it))
    return chat
st=lambda tool,**a:{'check':'ok','plan':'go','tool':tool,'args':a}
HELP='Commands: ?fish ?mine ?daily ?wheel [free|paid] ?crew <name> ?give <user> <amount> ?console'
class T(unittest.TestCase):
    def setUp(s):
        s.d=tempfile.mkdtemp();os.environ.update(AMI_HOME=s.d,AMI_LEARN_DIR=s.d+'/learned',AMI_NAME='Adam',AMI_ATEX_BIN='/bin/true');hp.reset()
    def tearDown(s):[os.environ.pop(k,None) for k in ('AMI_HOME','AMI_LEARN_DIR','AMI_ATEX_BIN')];hp.reset()
    def test_invented_tool_rejected(s):
        calc=lp.tool('calc','',{'expression':{'type':'string'}},['expression'],lambda expression:str(eval(expression)))
        r=lp.run('add',[calc],chat_of([st('hack_bank',amount='1'),st('calc',expression='2+5'),st('final',text='It is 7.')]))
        s.assertTrue(r['trace'][0]['rejected']);s.assertIn('no tool named',r['trace'][0]['out']);s.assertEqual(r['answer'],'It is 7.')
    def test_final_needs_real_observation(s):
        calc=lp.tool('calc','',{'expression':{'type':'string'}},['expression'],lambda expression:'7')
        r=lp.run('add',[calc],chat_of([st('final',text='42'),st('calc',expression='3+4'),st('final',text='7')]))
        s.assertTrue(r['trace'][0]['rejected']);s.assertEqual(r['answer'],'7')
    def test_step_cap(s):
        calc=lp.tool('calc','',{'expression':{'type':'string'}},['expression'],lambda expression:expression)
        r=lp.run('loop',[calc],chat_of([st('calc',expression=f'{i}*{i}x'+'y'*i) for i in range(77)]))
        s.assertLessEqual(len(r['trace']),lp.STEPS);s.assertEqual(r['answer'],'')
    def test_args_validated(s):
        t=lp.tool('set_timer','',{'seconds':{'type':'integer','minimum':30,'maximum':86400}},['seconds'],None)
        s.assertIn('between',lp.validate([t],st('set_timer',seconds=7))[2]);s.assertIn('needs',lp.validate([t],st('set_timer'))[2])
    def test_timer_persist_restore_bounds(s):
        s.assertIn('between',tm.add(29,'x'));s.assertIn('between',tm.add(86401,'x'))
        for i in range(7):s.assertIn('set',tm.add(30+i,'spin',now=1000,channel='bots',command='?wheel free'))
        s.assertIn('Already 7',tm.add(77,'x'));s.assertIn('set',tm.add(25200,'v',kind='validate',now=1000));s.assertIn('already pending',tm.add(25200,'v',kind='validate'))
        s.assertEqual(len(tm.load()),8);s.assertEqual(tm.due(now=1031)[0]['command'],'?wheel free');s.assertEqual(len(tm.load()),6)
    def test_compaction_keeps_pinned(s):
        seen=[];calc=lp.tool('calc','',{'expression':{'type':'string'}},['expression'],lambda expression:'R'*777+expression)
        r=lp.run('g',[calc],chat_of([st('calc',expression=str(i)) for i in range(6)]+[st('final',text='done')],seen),pinned=lambda:'Your Havoc balance: 1777',ctx=1777)
        s.assertTrue(r['memory']);last=seen[-1];s.assertIn('Your Havoc balance: 1777',last[0]['content']);s.assertTrue(any('WORKING MEMORY' in m['content'] for m in last));s.assertLess(lp.tokens(last),1777)
    def test_browse_ssrf_blocked(s):
        for u in ('http://127.0.0.1:8797/','http://localhost:8807/props','http://192.168.0.7/','http://100.114.40.251/','http://10.0.0.7/','http://example.com:7877/','file:///etc/passwd','http://user:pw@example.com/'):
            o=wb.browse(u);s.assertTrue(any(w in o for w in ('blocked','only opens','never sends')),u+' -> '+o)
    def test_havoc_multi_step_flow(s):
        h=H({'?help':HELP,'?wheel paid':'You still have 2 free spins: use ?wheel free.','?wheel free':'Adam spun the wheel and won 250 coins!','?crew':'Adam joined crew 7. Wait 1h 7m before switching again.'})
        m={'content':'@Adam play havoc for me','user_id':3,'username':'amnibro','id':77};hp.bind(h,'bots',m,False)
        a,tr,r=hx.run(h,'bots',m,False,'',chat_of([st('havoc_help'),st('play_havoc',command='wheel paid'),st('final',text='You still have 2 free spins: use ?wheel free.'),st('final',text='I spun the free wheel and won 250 coins.')]),7168)
        s.assertEqual([p['text'] for p in h.posted],['?help','?wheel free']);s.assertEqual(a,'I spun the free wheel and won 250 coins.');s.assertTrue(tr[2]['rejected'])
        f=al.load('adam');s.assertIn('havoc:command:mine',f);s.assertNotIn('havoc:command:crew',f);s.assertIn('havoc:command:wheel',f);s.assertNotIn('havoc:command:give',f);s.assertNotIn('havoc:command:console',f);s.assertIn('havoc:payout:?wheel free:250',f)
        s.assertTrue(hp.resolve('crew alpha')[1]);s.assertTrue(hp.resolve('give bob 7')[1]);s.assertTrue(hp.resolve('console')[1])
        s.assertIn('Last Havoc outputs',hx.pinned('bots'))
    def test_cooldown_pinned_and_timer_fire(s):
        h=H({'?crew':'Adam joined crew 7. Wait 1h 7m before switching again.','?fish':'Adam caught a trout!'});m={'content':'@Adam play crew','user_id':3,'id':9};hp.bind(h,'bots',m,False)
        hx.parse('bots','?crew','Adam joined crew 7. Wait 1h 7m before switching again.');s.assertIn('?crew',hx.pinned('bots'))
        hx.tools(h,'bots',m)[3]['fn'](seconds=30,goal='fish again',command='fish');t=tm.load()[0];s.assertEqual(t['command'],'?fish')
        a,r,_=hx.fire(h,t);s.assertEqual(h.posted[0]['text'],'?fish');s.assertEqual(h.posted[-1]['reply_to'],9);s.assertNotIn('Adam caught a trout!',a)
    def test_no_rate_limit(s):
        h=H({'?fish':'Adam caught a trout!'});hp.bind(h,'bots',{'content':'@Adam go fish','user_id':3},False)
        hp.play('fish','bots');hp.CTX.failed={};hp.play('fish','bots');s.assertEqual(len(h.posted),2)
    def test_haven_read_ignores_peer(s):s.assertNotIn('peer',hx.tools(H({}),'bots',{})[2]['fn'](limit=7))
    def test_learn_promote_demote_expire(s):
        d=al.DAY
        for i in range(3):al.observe('havoc:cooldown:?fish','1h','t','x',1000+i*d/2)
        s.assertEqual(al.validate('x',1000+d)[0],('havoc:cooldown:?fish','promote'));s.assertEqual(al.load('x')['havoc:cooldown:?fish']['tier'],'permanent')
        al.observe('havoc:cooldown:?fish','2h','t','x',1000+2*d);s.assertEqual(al.load('x')['havoc:cooldown:?fish']['tier'],'transient')
        s.assertFalse(al.validate('x',1000+2*d))
        al.observe('havoc:command:dog','works','t','x',1000);s.assertIn(('havoc:command:dog','expire'),al.validate('x',1000+8*d))
        al.observe('k','a','t','x',5);al.observe('k','b','t','x',6);s.assertEqual(al.load('x')['k']['value'],'b')
        s.assertTrue(al.lines('fish cooldown','x'));s.assertTrue((al.root('x')/'src'/'learned.md').is_file());s.assertIn('demote',(al.root('x')/'changes.log').read_text())
    def test_validate_rechecks_help(s):
        h=H({'?help':HELP});hx.parse('bots','?help',HELP);n=al.load('adam')['havoc:command:mine']['confirmations']
        hx.validate(h);s.assertEqual(h.posted[-1]['text'],'?help');s.assertEqual(al.load('adam')['havoc:command:mine']['confirmations'],n+1);s.assertEqual(tm.load()[0]['kind'],'validate')
    def test_wheel_claim_defers_to_sim_fact(s):
        from amni.serve import fairness as fa
        fa.pin_sim([{'wheel':'FREE_WHEEL','file':'wheel.js','slices':20,'weighted':False,'uniform':True,'spins':1000000,'freq':[{'pct':4.953,'exactPct':5.0},{'pct':5.056,'exactPct':5.0}]}],'o/havoc','ami')
        f=al.load('ami')['wheel:o/havoc:FREE_WHEEL'];s.assertEqual(f['tier'],'permanent');s.assertEqual(f['source'],'fair_sim seed 7777')
        bad='The free wheel has 11 distinct slices with varying probabilities: cash 20%, lose 20%, spin again 10%.'
        s.assertIn('11 slices',fa.conflict(bad,fa.wheel_facts('ami')))
        n=[];out=fa.defer(bad,lambda:n.append(1),lambda ms:{'choices':[{'message':{'content':bad}}]},[{'role':'system','content':'x'}],'ami')
        s.assertEqual(n,[1]);s.assertIn('20 slices',out);s.assertNotIn('11',out)
        fixed='The free wheel has 20 equal slices, each about 5% per spin.'
        s.assertEqual(fa.defer(bad,None,lambda ms:{'choices':[{'message':{'content':fixed}}]},[{'role':'system','content':'x'}],'ami'),fixed)
        s.assertEqual(fa.defer(fixed,None,None,None,'ami'),fixed)
    def test_privacy_filter_and_persona(s):
        import os,tempfile
        from amni.serve import priv_out as po,haven_ami as ha
        f=tempfile.NamedTemporaryFile('w',delete=False);f.write('SecretFirst\tAmnibro\nSecretLast\tAmnibro\nsecretlogin\tthe host\n');f.close();os.environ['AMI_PRIV_FILE']=f.name;os.environ['AMI_NAME']='Ami'
        out=po.scrub("Hey SecretFirst! I'm Rikku, and I've got your back. Ask secretlogin on SecretLast's box.")
        s.assertNotIn('SecretFirst',out);s.assertNotIn('SecretLast',out);s.assertNotIn('Rikku',out,out);s.assertNotIn('secretlogin',out.lower());s.assertIn('Amnibro',out);s.assertIn('Ami',out);s.assertTrue(po.check(out));s.assertFalse(po.check("I'm Rikku"))
        os.environ.pop('AMI_PRIV_FILE',None)
    def test_topic_routing_skips_other_games(s):
        from amni.serve import haven_ami as ha
        s.assertFalse(ha.about_wheel("why y'all talkin about Havoc wheel when I ask about 007 AUF"))
        s.assertFalse(ha.about_havoc("why y'all talkin about Havoc wheel when I ask about 007 AUF"))
        s.assertFalse(ha.about_wheel('what is golden accuracy in agent under fire'))
        s.assertFalse(ha.about_havoc('what is golden accuracy* in agent under fire'))
        s.assertFalse(ha.about_wheel('he wasnt talking about havoc'))
        s.assertFalse(ha.about_havoc("he wasn't talking about havoc"))
        s.assertFalse(ha.about_wheel('what is a ghost in Phasmophobia'))
        s.assertTrue(ha.about_wheel('is the havoc wheel fair?'))
        s.assertTrue(ha.about_havoc('@Adam can you play with havoc'))
        s.assertFalse(ha.about_wheel('@Adam can you play with havoc'))
    def test_junk_command_rejected(s):
        h=H({});hp.bind(h,'bots',{'content':'@Adam can you play with havoc','user_id':3},False)
        s.assertIn('not an allowed',hp.play('hello','bots'));s.assertEqual(h.posted,[])
        s.assertIn('not an allowed',hp.play('hello world','bots'));s.assertEqual(h.posted,[])
    def test_havoc_gif_not_read(s):
        from amni.serve import haven_ami as ha
        s.assertTrue(ha.from_havoc({'username':'havoc','content':'https://x/jackpot.gif'}))
        s.assertTrue(ha.from_havoc({'username':'amnibro','content':'wow','replyContext':{'username':'havoc','content':'gif'}}))
        s.assertEqual(ha.image_context({'username':'havoc','content':'https://i.imgur.com/x.gif'}), '')
    def test_weather_graceful(s):
        from amni.serve import server_tools as st
        # force failure by pointing at a blocked host via monkeypatch
        def boom(*a,**k):raise OSError('ssrf_blocked: test')
        real=st.weather
        import amni.serve.code_safety as cs
        old=cs.safe_urlopen;cs.safe_urlopen=boom
        try:s.assertIn("can't reach weather",st.weather('Albany').lower())
        finally:cs.safe_urlopen=old
    def test_lang_retry_then_admit(s):
        from amni.serve import lang_reply as lr
        s.assertTrue(lr.ok('这是中文。','zh','hello'))
        s.assertTrue(lr.ok('Это русский текст.','ru','hello'))
        s.assertIn("can't reliably",lr.polish([],'hello','Now chinese','hello',lambda ms:{'choices':[{'message':{'content':'hello'}}]}).lower())
        s.assertEqual(lr.polish([],'hello','Now russian','hello',lambda ms:{'choices':[{'message':{'content':'Это перевод.'}}]}),'Это перевод.')
    def test_normal_path_compacts(s):
        from amni.serve import agent_loop as lp
        msgs=[{'role':'system','content':'s'},{'role':'user','content':'GOAL x'}]+[{'role':'user','content':'OBSERVATION '+('z'*400)} for _ in range(12)]+[{'role':'user','content':'q'}]
        out,mem=lp.compact(msgs,200,keep=2)
        s.assertTrue(mem or any('WORKING MEMORY' in m['content'] for m in out));s.assertLess(lp.tokens(out),lp.tokens(msgs))
if __name__=='__main__':unittest.main()
