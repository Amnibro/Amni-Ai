import time,unittest
from amni.serve import havoc_play as hp,helium_tools as ht,haven_ami as ha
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
        s.assertEqual([p['text'] for p in h.posted],['?wheel free'])
        a,tr=hp.ensure('You still have 2 free spins: use ?wheel free.',[{'tool':'play_havoc'}],'@Adam can you play with havoc','bots')
        s.assertNotIn('use ?wheel free',a);s.assertIn('won 250 coins',a);s.assertEqual(len(h.posted),1)
    def test_paid_hint_runs_free_next(s):
        h=SeqH(WHEEL);hp.bind(h,'bots',{'content':'@Adam spin the paid wheel','user_id':3},False)
        out=hp.play('wheel paid','bots')
        s.assertEqual([p['text'] for p in h.posted],['?wheel paid','?wheel free']);s.assertIn('won 250 coins',out)
        s.assertIn('already ran',hp.play('wheel paid','bots'));s.assertEqual(len(h.posted),2)
    def test_use_free_wheel_spin_forces_tool(s):
        h=SeqH(WHEEL);msg='@Adam use the free wheel spin';hp.bind(h,'bots',{'content':msg,'user_id':3},False)
        s.assertEqual(hp.pick(msg),'?wheel free')
        a,tr=hp.ensure('You still have 2 free spins: use ?wheel free.',[],msg,'bots')
        s.assertEqual([p['text'] for p in h.posted],['?wheel free']);s.assertNotIn('use ?wheel free',a);s.assertEqual(tr[-1]['tool'],'play_havoc')
    def test_self_formatted_command_runs_tool(s):
        h=SeqH(WHEEL);msg='@Adam spin the wheel';hp.bind(h,'bots',{'content':msg,'user_id':3},False)
        a,tr=hp.ensure('[47798] Adam: ?wheel free',[],msg,'bots')
        s.assertEqual([p['text'] for p in h.posted],['?wheel free']);s.assertNotIn('[47798]',a)
    def test_never_deny_account(s):
        h=SeqH({'?money':'Adam has 1200 coins.'});msg='@Adam check your balance';hp.bind(h,'bots',{'content':msg,'user_id':3},False)
        s.assertTrue(hp.asked(msg))
        a,tr=hp.ensure("I don't have a user account on Havoc.",[],msg,'bots')
        s.assertEqual([p['text'] for p in h.posted],['?money']);s.assertNotIn('account',a);s.assertIn('1200',a)
    def test_how_much_you_have(s):s.assertTrue(hp.asked('@Ami how much do you have'));s.assertEqual(hp.pick('how much do you have'),'?money')
    def test_plain_ts(s):s.assertEqual(ha.plain_ts('ready <t:1795839697:R>'),'ready '+__import__('datetime').datetime.fromtimestamp(1795839697,__import__('zoneinfo').ZoneInfo('America/New_York')).strftime('%b %-d, %-I:%M %p ET'))
    def test_mention_routing(s):
        h=FakeH(None);h.mine=set();h.me={'id':1,'username':'Adam'};__import__('os').environ['AMI_PEERS']='Ami,Adam';__import__('os').environ['AMI_NAME']='Adam'
        s.assertFalse(ha.addressed(h,{'username':'amnibro','content':'@ami what do you think','reply_to':None}))
        s.assertTrue(ha.addressed(h,{'username':'amnibro','content':'@Adam and @ami spin','reply_to':None}))
        s.assertFalse(ha.addressed(h,{'username':'havoc','content':'@Adam you won'}))


    def test_goal_loop_shop_fish_sell(s):
        earn='@Adam figure out the best way to earn 1000 dollars in Havoc bot and do it'
        keep='@Ami continue playing with Havoc until you reach 10,000'
        for who,msg,goal in (('Adam',earn,1000),('Ami',keep,10000)):
            with s.subTest(who=who):
                s.assertTrue(hp.asked(msg));s.assertTrue(hp.is_goal(msg));s.assertEqual(hp.goal_amount(msg),goal)
                hp.reset()
                replies={'?fish':'You need a fishing pole. Check ?shop (free one)','?shop':'Shop:\n1. Fishing Pole — FREE\n2. Pickaxe — 100','?shop buy 1':'You bought a Fishing Pole.','?daily':'Daily already claimed.','?sell all':'You sold everything and now have $1200.','?mine':'You mined pyrite. It went into your Backpack.'}
                # after pole, fish succeeds and then sell all hits the goal (1200) for 1000; for 10000 keep going until cap or we add more money
                if goal==1000:
                    replies['?fish']='You need a fishing pole. Check ?shop (free one)'
                h=SeqH(replies)
                def wait(ch,user,reply_to=None,t=10):
                    cmd=h.posted[-1]['text']
                    if cmd=='?fish' and any(p['text']=='?shop buy 1' for p in h.posted):
                        return {'username':'havoc','content':'You caught a bass. It went into your Backpack.'}
                    return {'username':'havoc','content':h.replies.get(cmd,'')}
                h.wait_from=wait
                hp.bind(h,'bots',{'content':msg,'user_id':8,'username':'sn0wdrift'},False)
                out=hp.goal_play('bots')
                cmds=[p['text'] for p in h.posted]
                s.assertIn('?shop',cmds);s.assertIn('?shop buy 1',cmds);s.assertNotIn('?shop buy fishing pole',cmds);s.assertTrue(any(c=='?fish' for c in cmds))
                s.assertNotIn('I need to check',out);s.assertNotIn('act as another user',out.lower())
                s.assertNotIn('\n',out)
                if goal==1000:
                    s.assertRegex(out,r'\$12 ?00|1200');s.assertIn('1000',out)
                    s.assertLessEqual(len(cmds),30)
                s.assertTrue(out.lower().startswith('reached') or 'Balance' in out or 'Reached' in out)

    def test_goal_stops_for_energy_owner_and_cap(s):
        msg='@Adam earn 1000 dollars in Havoc and do it'
        h=SeqH({'?fish':'Out of energy. Need more energy to fish.','?shop':'Shop closed.'})
        hp.reset();hp.bind(h,'bots',{'content':msg,'user_id':8},False)
        out=hp.goal_play('bots')
        s.assertEqual([p['text'] for p in h.posted],['?fish'])
        s.assertIn('energy',out.lower());s.assertIn('Next:',out)
        class StopH(SeqH):
            def read(s,ch,limit=17):
                return [{'user_id':10,'username':'Amnibro','text':'stop playing','content':'stop playing'}] if len(s.posted)>=2 else []
        h2=StopH({'?fish':'You caught a bass. It went into your Backpack.','?sell all':'Sold. You now have $50.','?daily':'Daily already claimed.','?mine':'Mined pyrite.'})
        hp.reset();hp.bind(h2,'bots',{'content':msg,'user_id':8},False)
        out2=hp.goal_play('bots')
        s.assertLessEqual(len(h2.posted),7)
        s.assertIn('Stopped',out2)
        # cap
        h3=SeqH({});hp.reset();hp.bind(h3,'bots',{'content':'@Ami continue playing with Havoc until you reach 10,000','user_id':8},False)
        def wait3(ch,user,reply_to=None,t=10):
            return {'username':'havoc','content':'You caught a bass. It went into your Backpack.'}
        h3.wait_from=wait3
        # sell all never raises balance enough
        orig=hp.next_cmd
        def no_sell(reply,last,ran,goal,bal):
            c=orig(reply,last,ran,goal,bal)
            return '?fish' if c=='?sell all' else c
        hp.next_cmd=no_sell
        try:out3=hp.goal_play('bots')
        finally:hp.next_cmd=orig
        s.assertEqual(len(h3.posted),30)
        s.assertIn('30 command',out3)

    def test_ensure_rewrites_act_as_user_refusal(s):
        msg='@Ami continue playing with Havoc until you reach 10,000'
        replies={'?fish':'You need a fishing pole. Check ?shop (free one)','?shop':'Shop:\n1. Fishing Pole — FREE','?shop buy 1':'You bought a Fishing Pole.','?daily':'Daily already claimed.'}
        h=SeqH(replies)
        def wait(ch,user,reply_to=None,t=10):
            cmd=h.posted[-1]['text']
            if cmd=='?fish' and any(p['text']=='?shop buy 1' for p in h.posted):
                return {'username':'havoc','content':'You caught a bass. It went into your Backpack.'}
            if cmd=='?sell all':
                return {'username':'havoc','content':'You sold everything and now have $12000.'}
            return {'username':'havoc','content':h.replies.get(cmd,'')}
        h.wait_from=wait
        hp.reset();hp.bind(h,'bots',{'content':msg,'user_id':8},False)
        a,tr=hp.ensure("I can't play the bot for you, I'm not allowed to act as another user.",[],msg,'bots')
        s.assertIn('?shop',[p['text'] for p in h.posted])
        s.assertNotIn('act as another user',a.lower());s.assertNotIn("can't play the bot for you",a.lower())
        s.assertIn('12000',a);s.assertEqual(tr[-1]['tool'],'play_havoc')

    def test_shop_buy_parses_list_number(s):
        s.assertEqual(hp.shop_buy('Shop:\n1. Fishing Pole — FREE\n2. Pickaxe — 100'),'?shop buy 1')
        s.assertEqual(hp.shop_buy('#3 Fishing Rod  50'),'?shop buy 3')
        s.assertEqual(hp.slow_wait('Slow down! Try ?shop again in 1s'),2)
        s.assertEqual(hp.slow_wait('try again in 3 seconds'),4)
        s.assertIsNone(hp.slow_wait('On cooldown. Wait another 5 min'))
        s.assertEqual(hp._blocked('On cooldown. Wait another 5 min'),'cooldown')
        s.assertFalse(hp._blocked('Slow down! Try ?shop again in 1s'))
    def test_goal_retries_slowdown_and_uses_item_number(s):
        sleeps=[]
        orig=time.sleep
        time.sleep=lambda n:sleeps.append(n)
        try:
            n={'buy':0}
            replies={'?fish':'You need a fishing pole. Check ?shop','?shop':'Shop:\n1. Fishing Pole — FREE\n2. Pickaxe — 100'}
            h=SeqH(replies)
            def wait(ch,user,reply_to=None,t=10):
                cmd=h.posted[-1]['text']
                if cmd=='?shop buy 1':
                    n['buy']+=1
                    if n['buy']==1:return {'username':'havoc','content':'Slow down! Try ?shop again in 1s'}
                    return {'username':'havoc','content':'You bought a Fishing Pole.'}
                if cmd=='?fish' and n['buy']>=2:return {'username':'havoc','content':'You caught a bass. It went into your Backpack.'}
                if cmd=='?sell all':return {'username':'havoc','content':'You sold everything and now have $12000.'}
                if cmd=='?daily':return {'username':'havoc','content':'Daily already claimed.'}
                return {'username':'havoc','content':h.replies.get(cmd,'')}
            h.wait_from=wait
            hp.reset();hp.GAP=0;hp._LAST[0]=0;hp.bind(h,'bots',{'content':'@Adam keep playing until you reach 10000','user_id':8},False)
            out=hp.goal_play('bots')
            cmds=[p['text'] for p in h.posted]
            s.assertIn('?shop',cmds);s.assertIn('?shop buy 1',cmds);s.assertNotIn('?shop buy fishing pole',cmds)
            s.assertGreaterEqual(cmds.count('?shop buy 1'),2)
            s.assertIn(2,sleeps)
            s.assertIn('12000',out)
        finally:
            time.sleep=orig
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
