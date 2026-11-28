import json,os,tempfile,time,unittest
D=tempfile.mkdtemp();os.environ.update(AMI_LEARN_DIR=D+'/learned',AMI_SCRATCH_DIR=D+'/scratch',AMI_HOME=D+'/home');os.environ.pop('AMNI_GGUF_URL',None)
from amni.eval import reason_games as rg
from amni.serve import agent_learn as al,havoc_play as hp,reason_loop as rl
def script(cmds,kind='act'):
    it=iter(cmds)
    def chat(msgs,sch=None,mx=277,think=False,temp=0.2,top_p=0.8):
        if sch is None:return 'private musing'
        c=next(it,None)
        return json.dumps({'thought':'Thought: secret why','hypothesis':'h','plan':'p','learned':'?shop <number> buys an item' if c=='?fish' else '','kind':kind if c is not None else 'give_up','command':c or '','subgoal':c if kind=='subgoal' else ''})
    return chat
SF={'name':'starforge','prefix':'!','help':['!help'],'user':'quartermaster','guard':lambda c,ow:rl.guard(c,'!',ow)}
class T(unittest.TestCase):
    def setUp(s):
        s.clock=rg.Clock().__enter__();hp.GAP=0;hp._LAST[0]=0;hp._bot=lambda:'adam'
    def tearDown(s):s.clock.__exit__();hp.GAP=2.0
    def havoc(s,cmds,msg='@Adam keep playing havoc until you reach $400',owner=False,kind='act'):
        g=rg.Havoc('Adam');h=rg.H(g);hp.bind(h,'bots',{'content':msg,'user_id':10 if owner else 8,'id':int(time.time()*1000)},owner);hp.CTX.chat=script(cmds,kind)
        try:out=hp.goal_play('bots')
        finally:hp.CTX.chat=None
        return g,h,out,hp.CTX.reason
    def test_reaches_goal_from_help_syntax_and_promotes_facts(s):
        g,h,out,r=s.havoc(['?help','?daily','?shop','?shop buy fishing pole','?shop buy fishing pole','?shop 1']+['?fish']*6+['?sell all'])
        s.assertTrue(out.startswith('Reached'),out);s.assertGreaterEqual(g.bal,400);s.assertEqual(h.posted.count('?shop buy fishing pole'),1)
        s.assertNotIn('secret',out);s.assertNotIn('\n',out);s.assertEqual(r['end'],'goal reached')
        s.assertTrue({'thought','action','obs','help','lesson'}<= {k for k,_ in r['scratch']})
        f=al.load('adam');s.assertIn('havoc:works:shop',f);s.assertTrue(any(k.startswith('havoc:lesson:shop buy') for k in f));s.assertTrue(any(k.startswith('havoc:wait:fish') for k in f))
        s.assertFalse(any(rl.pad_root('adam').iterdir()) if rl.pad_root('adam').is_dir() else False)
    def test_transfer_blocked_unless_owner_and_owner_stop(s):
        g,h,out,r=s.havoc(['?give @sn0wdrift 50'])
        s.assertEqual(h.posted,[])
        g,h,out,r=s.havoc(['?give @sn0wdrift 50'],'@Adam keep playing havoc and ?give @sn0wdrift 50',owner=True)
        s.assertEqual(h.posted[:1],['?give @sn0wdrift 50'])
        o=hp.owner_stop;hp.owner_stop=lambda h,ch:True
        try:g,h,out,r=s.havoc(['?daily'])
        finally:hp.owner_stop=o
        s.assertEqual(h.posted,[]);s.assertIn('Stopped',out)
    def test_command_cap_and_abstain(s):
        g,h,out,r=s.havoc(['?money']*77,'@Adam keep playing havoc until you reach 99999')
        s.assertLessEqual(len(h.posted),rl.MAX_CMDS);s.assertIn('Next:',out)
        g,h,out,r=s.havoc(['?daily'],kind='abstain')
        s.assertEqual(h.posted,[]);s.assertEqual(r['end'],'abstained')
    def test_subgoal_depth_capped(s):
        g,h,out,r=s.havoc(['earn money']*77,kind='subgoal')
        s.assertLessEqual(max(t['depth'] for t in r['trace']),rl.DEPTH);s.assertEqual(h.posted,[])
    def test_unseen_game_generic_guard(s):
        g=rg.Starforge('Adam');h=rg.H(g);hp.bind(h,'bots',{'content':'x','user_id':8},False)
        r=rl.run('reach 400 credits',SF,lambda c:hp._send(h,'bots',c,g.user),script(['!help','!manual','!stipend','!depot','!depot buy D1','!depot acquire D1']+['!drill ceres']*8+['!salvage everything','!give bob 5']),'adam','bots',400)
        s.assertGreaterEqual(g.cr,400);s.assertEqual(r['end'],'goal reached');s.assertNotIn('!give bob 5',h.posted)
    def test_private_and_gate(s):
        s.assertEqual(rl.private('<think>x</think>Hypothesis: y\nScratchpad: z\nYo!'),'Yo!')
        for t,o,w in rg.INTENTS:s.assertEqual(hp.asked(t,o),w,t)
        s.assertEqual(rl.outcome(rg.HAVOC_HELP),'ok');s.assertEqual(rl.outcome('Slow down! Try ?shop again in 1s'),'wait');s.assertEqual(rl.money('You now have $50.00.'),50)
if __name__=='__main__':unittest.main()
