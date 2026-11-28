import json,os,tempfile,time,unittest
D=tempfile.mkdtemp();os.environ.update(AMI_LEARN_DIR=D+'/learned',AMI_SCRATCH_DIR=D+'/scratch',AMI_PTEX_DIR=D+'/ptex')
from amni.serve import agent_learn as al,havoc_play as hp,helium_tools as ht,haven_ami as ha
class FakeH:
    def __init__(s,reply,delay=0):
        s.posted=[];s.reply=reply;s.delay=delay;s.cv=__import__('threading').Condition();s.box={};s.chans=[{'name':'bots','code':'bots'}];s.me={'id':1,'username':'Adam'}
    def channel(s,name):return s.chans[0]
    def post(s,ch,text,reply_to=None,image=None):
        s.posted.append({'ch':ch,'text':text,'reply_to':reply_to});return {'ok':True,'channel':ch,'message_id':7}
    def wait_from(s,ch,user,reply_to=None,t=10):
        if s.delay:time.sleep(s.delay)
        return s.reply
    def read(s,ch,limit=17):return []
class SeqH(FakeH):
    def __init__(s,replies):super().__init__(None);s.replies=replies
    def wait_from(s,ch,user,reply_to=None,t=10):return {'username':'havoc','content':s.replies.get(s.posted[-1]['text'],'')}
WHEEL={'?wheel paid':'You still have 2 free spins: use ?wheel free.','?wheel free':'Adam spun the wheel and won 250 coins!'}
class T(unittest.TestCase):
    def setUp(s):
        hp.reset();hp.GAP=0;hp._LAST[0]=0;hp.bind(None,'bots',{'content':'@Adam can u play this havoc game','user_id':3},False)
    def tearDown(s):
        hp.GAP=2.0;hp._LAST[0]=0
    def test_asked_current_only(s):
        s.assertTrue(hp.asked('@Adam can u play this havoc game'))
        s.assertTrue(hp.asked('You try'))
        s.assertTrue(hp.asked('try it'))
        s.assertTrue(hp.asked('@Ami Havoc bot is in this current Haven channel. Can you please interact with it'))
        s.assertTrue(hp.asked("Yes but im asking YOU to do it. Run the commands and do it yourself. On the current account you're on"))
        s.assertTrue(hp.asked('interact with it'))
        s.assertFalse(hp.asked('How do I self-host Haven?'))
        s.assertFalse(hp.asked('Now chinese'))
        s.assertFalse(hp.asked('Can you rewrite it in helium and propose 3 improvements'))
    def test_allow_free_and_paid(s):
        for c in ('?fish','mine','?daily','?wheel','?wheel free','?spin paid','?wheel buy','?bet','?bet record','?bet coin 100','?bet wheel all','?money','?balance','?stats extra','?help','?charm list','?value pyrite','?top','?gdp','?cat'):
            got,err=hp.resolve(c,False);s.assertFalse(err,msg=f'{c}: {err}');s.assertTrue(got.startswith('?'),msg=c)
        s.assertEqual(hp.resolve('spin paid',False),('?wheel paid',''))
    def test_block_transfers_unless_owner(s):
        for c in ('?give Amnibro 100','?zelle Amnibro 50','?gift Amnibro pyrite'):
            got,err=hp.resolve(c,False);s.assertFalse(got);s.assertIn('Transfers',err)
            got,err=hp.resolve(c,True);s.assertTrue(got.startswith('?'));s.assertFalse(err)
        for c in ('?shop','?shop 1','?shop buy fishing pole','?sell all','?sell pyrite','?buy fishing pole','?hunt small','?crew hire fish','?energy','?cooldown'):
            got,err=hp.resolve(c,False);s.assertFalse(err,msg=f'{c}: {err}');s.assertTrue(got.startswith('?'),msg=c)
        for c in ('?give','?wheel odds','hc wheel.js'):
            got,err=hp.resolve(c,False);s.assertFalse(got,msg=c)
    def test_play_posts_and_summarizes(s):
        h=FakeH({'username':'havoc','content':"Amnibro mined Pyrite (Fool's Gold) (common)!",'reply_to':7})
        hp.bind(h,'bots',{'content':'@Adam can u play this havoc game','user_id':3},False)
        out=hp.play('mine','bots')
        s.assertEqual(h.posted,[{'ch':'bots','text':'?mine','reply_to':None}])
        s.assertEqual(out,"Havoc: Amnibro mined Pyrite (Fool's Gold) (common)!")
        s.assertNotIn('\n',out)
    def test_no_play_from_history_or_quote(s):
        h=FakeH({'username':'havoc','content':'mined Pyrite','reply_to':7})
        hp.bind(h,'bots',{'content':'What does that mean?','user_id':3},False)
        out=hp.play('mine','bots')
        s.assertFalse(h.posted);s.assertIn('CURRENT message',out)
    def test_owner_gift_and_stranger_bet(s):
        h=FakeH({'username':'havoc','content':'You gave 100 to Amnibro.','reply_to':7})
        hp.bind(h,'bots',{'content':'@Adam give Amnibro 100 and play','user_id':3},False)
        s.assertIn('Transfers',hp.play('?give Amnibro 100','bots'));s.assertFalse(h.posted)
        hp.bind(h,'bots',{'content':'@Adam please give Amnibro 100','user_id':10},True)
        s.assertTrue(hp.play('?give Amnibro 100','bots').startswith('Havoc:'))
        h2=FakeH({'username':'havoc','content':'You bet $100 on the wheel and won!','reply_to':7})
        hp.reset();hp.bind(h2,'bots',{'content':'@Adam bet on the wheel','user_id':3},False)
        s.assertEqual(hp.play('?bet wheel 100','bots'),'Havoc: You bet $100 on the wheel and won!')
    def test_timeout_summary(s):
        h=FakeH(None);hp.bind(h,'bots',{'content':'You try','user_id':3},False)
        s.assertIn('did not reply',hp.play('fish','bots'))
        s.assertEqual(h.posted[0]['text'],'?fish')
    def test_anti_copy_havoc(s):
        havoc="Amnibro mined Pyrite (Fool's Gold) (common)! It went into your Backpack."
        copied='```\nAmnibro mined Pyrite (Fool\'s Gold) (common)! It went into your Backpack.\n```\nYou can run the wheel.js command directly with hc wheel.js'
        own='I posted ?mine and Havoc said I found pyrite (common).'
        prior=hp.priors([{'id':1,'user':'havoc','text':havoc},{'id':2,'user':'Adam','text':'hi'}],{'id':3,'content':'You try'},'')
        s.assertIn(havoc,prior);s.assertTrue(ha.copied(copied,prior));s.assertFalse(ha.copied(own,prior))
    def test_verify_rejects_hc_js(s):
        bad='You can run the wheel.js command directly with hc wheel.js'
        q='@Adam can u play this havoc game'
        s.assertTrue(ht.verify(bad,q));s.assertIn('.amni',ht.verify(bad,q))
        s.assertFalse(ht.verify('Posted ?mine and Havoc answered with pyrite.',q))
        s.assertFalse(ht.verify('WebAssembly is `hc build --web file.amni -o out.wasm`.','how do I make helium wasm'))
        s.assertTrue(ht.verify('Run it with `hc run wheel.js`.','play the havoc wheel'))
    def test_does_not_reply_to_havoc(s):
        h=type('H',(),{})();h.me={'id':1101,'username':'Adam'};h.mine={77}
        s.assertFalse(ha.addressed(h,{'user_id':9,'username':'havoc','content':'You still have 2 free spins: use `?wheel free`.','reply_to':77,'replyContext':{'user_id':1101}}))
        s.assertTrue(ha.addressed(h,{'user_id':3,'username':'Amnibro','content':'@Adam interact with it','replyContext':{}}))
    def test_from_peer_skips_adam_not_havoc(s):
        peer='Adam' if (ha.name() or '').lower()=='ami' else 'Ami'
        s.assertTrue(ha.from_peer({'username':peer}))
        s.assertFalse(ha.from_peer({'username':'havoc'}))
        s.assertFalse(ha.from_peer({'username':'Havoc'}))
        s.assertFalse(ha.from_peer({'username':'Amnibro'}))
    def test_settle_drops_invented_hc(s):
        bad='You can run the wheel.js command directly with hc wheel.js'
        out=ha.settle([{'role':'system','content':'x'}],bad,'@Adam can u play this havoc game',lambda ms: {'choices':[{'message':{'content':bad}}]})
        s.assertNotIn('hc wheel.js',out);s.assertIn('invent',out.lower())
    def test_invented_wheel_subs(s):
        s.assertTrue(hp.invented('Type `?wheel odds` or `?wheel help` to see the table.'))
        s.assertIn('?wheel help',hp.invented('Type `?wheel help`'))
        s.assertFalse(hp.invented('I posted `?wheel paid` and then `?fish`.'))
        s.assertFalse(hp.resolve('wheel help',False)[0])
        s.assertFalse(hp.resolve('wheel odds',False)[0])
        out=ha.settle([{'role':'system','content':'x'}],'Try `?wheel help` and `?wheel odds`.','@Ami please interact with it',lambda ms:{'choices':[{'message':{'content':'Try `?wheel help` and `?wheel odds`.'}}]})
        s.assertNotEqual(out,'Try `?wheel help` and `?wheel odds`.');s.assertIn('do not exist',out.lower())
    def test_transcript_play_with_havoc_no_parrot(s):
        h=SeqH(WHEEL);hp.bind(h,'bots',{'content':'@Adam can you play with havoc','user_id':3},False)
        out=hp.play('wheel paid','bots')
        s.assertEqual([p['text'] for p in h.posted],['?wheel paid','?wheel free'])
        a,tr=hp.ensure('You still have 2 free spins: use ?wheel free.',[{'tool':'play_havoc'}],'@Adam can you play with havoc','bots')
        s.assertNotIn('use ?wheel free',a);s.assertIn('won 250 coins',a);s.assertEqual(len(h.posted),2)
    def test_paid_hint_runs_free_next(s):
        h=SeqH(WHEEL);hp.bind(h,'bots',{'content':'@Adam spin the paid wheel','user_id':3},False)
        out=hp.play('wheel paid','bots')
        s.assertEqual([p['text'] for p in h.posted],['?wheel paid','?wheel free']);s.assertIn('won 250 coins',out)
        s.assertIn('already ran',hp.play('wheel paid','bots'));s.assertEqual(len(h.posted),2)
    def test_use_free_wheel_spin_forces_tool(s):
        h=SeqH(WHEEL);msg='@Adam use the free wheel spin';hp.bind(h,'bots',{'content':msg,'user_id':3},False)
        s.assertEqual(hp.pick(msg),'');al.observe('havoc:works:wheel','works: ?wheel free','t',hp._bot());s.assertEqual(hp.pick(msg),'?wheel free')
        a,tr=hp.ensure('You still have 2 free spins: use ?wheel free.',[],msg,'bots')
        s.assertEqual([p['text'] for p in h.posted],['?wheel free']);s.assertNotIn('use ?wheel free',a);s.assertEqual(tr[-1]['tool'],'play_havoc')
    def test_self_formatted_command_runs_tool(s):
        h=SeqH(WHEEL);msg='@Adam spin the wheel';hp.bind(h,'bots',{'content':msg,'user_id':3},False)
        a,tr=hp.ensure('[47798] Adam: ?wheel free',[],msg,'bots')
        s.assertEqual([p['text'] for p in h.posted],['?wheel free']);s.assertNotIn('[47798]',a)
    def test_never_deny_account(s):
        h=SeqH({'?money':'Adam has 1200 coins.'});msg='@Adam check your balance';hp.bind(h,'bots',{'content':msg,'user_id':3},False)
        s.assertTrue(hp.asked(msg));it=iter([{'reading':'show balance','goal_conf':8,'progress':'see cash','dead_ends':'none','open':'','question':''},{'happened':'','cause':'none','belief':'','criteria':'','goal_conf':8,'align':'balance','move_conf':8,'kind':'act','command':'?money','subgoal':'','question':''}])
        hp.CTX.chat=lambda *a,**k:json.dumps(next(it,{'happened':'saw 1200','cause':'rule','belief':'','criteria':'','goal_conf':8,'align':'','move_conf':8,'kind':'done','command':'','subgoal':'','question':''}))
        try:a,tr=hp.ensure("I don't have a user account on Havoc.",[],msg,'bots')
        finally:hp.CTX.chat=None
        s.assertEqual([p['text'] for p in h.posted],['?money']);s.assertNotIn('account',a);s.assertIn('1200',a)
    def test_how_much_you_have(s):s.assertTrue(hp.asked('@Ami how much do you have'));s.assertEqual(hp.pick('how much do you have'),'')
    def test_plain_ts(s):s.assertEqual(ha.plain_ts('ready <t:1795839697:R>'),'ready '+__import__('datetime').datetime.fromtimestamp(1795839697,__import__('zoneinfo').ZoneInfo('America/New_York')).strftime('%b %-d, %-I:%M %p ET'))
    def test_mention_routing(s):
        h=FakeH(None);h.mine=set();h.me={'id':1,'username':'Adam'};__import__('os').environ['AMI_PEERS']='Ami,Adam';__import__('os').environ['AMI_NAME']='Adam'
        s.assertFalse(ha.addressed(h,{'username':'amnibro','content':'@ami what do you think','reply_to':None}))
        s.assertTrue(ha.addressed(h,{'username':'amnibro','content':'@Adam and @ami spin','reply_to':None}))
        s.assertFalse(ha.addressed(h,{'username':'havoc','content':'@Adam you won'}))


    def test_ensure_rewrites_act_as_user_refusal(s):
        import json
        msg='@Ami continue playing with Havoc until you reach 10,000'
        h=SeqH({'?help':'**Havoc commands**\n`?daily` claim cash\n`?sell all` sell\n`?shop <number>` buy','?daily':'You claimed $100.00! You now have $12000.00.'})
        it=iter(['?help','?daily'])
        hp.reset();hp.bind(h,'bots',{'content':msg,'user_id':8},False);hp.CTX.chat=lambda m,sch=None,*a:'' if sch is None else json.dumps({'thought':'t','hypothesis':'h','plan':'p','learned':'','kind':'act','command':next(it,'?money'),'subgoal':''})
        try:a,tr=hp.ensure("I can't play the bot for you, I'm not allowed to act as another user.",[],msg,'bots')
        finally:hp.CTX.chat=None
        s.assertIn('?daily',[p['text'] for p in h.posted]);s.assertNotIn('act as another user',a.lower());s.assertIn('12000',a);s.assertEqual(tr[-1]['tool'],'play_havoc')
    def test_chat_ask_never_plays(s):
        for t in ('give me some good ideas for my wife','@Adam give me a good pep talk, rough day','@Adam play it cool, what do you think of the new keyboard?'):
            s.assertFalse(hp.asked(t,True),t)
        h=FakeH({'content':'pole broke'});hp.bind(h,'bots',{'content':'give me some good ideas for my wife','user_id':10},True)
        out=hp.play('','bots');s.assertFalse(h.posted);s.assertTrue(any(w in out.lower() for w in ('do not play','asks to play','no game command')))
    def test_min_gap_between_havoc_commands(s):
        sleeps=[]
        orig=time.sleep
        time.sleep=lambda n:sleeps.append(n)
        try:
            h=SeqH({'?fish':'You caught a bass.','?daily':'Daily already claimed.'})
            hp.reset();hp.GAP=2.0;hp._LAST[0]=0;hp.bind(h,'bots',{'content':'@Adam play havoc','user_id':8},False)
            hp._send(h,'bots','?fish');hp._send(h,'bots','?daily')
            s.assertTrue(any(x>=1.9 for x in sleeps))
        finally:
            time.sleep=orig;hp.GAP=0;hp._LAST[0]=0

if __name__=='__main__':unittest.main()
