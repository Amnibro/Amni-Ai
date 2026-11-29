import os,unittest
from types import SimpleNamespace
from amni.serve import haven_ami as ha
class FakeH:
    def __init__(s,username='Adam',uid=1101,mine=None):
        s.me={'id':uid,'username':username};s.mine=set(mine or [])
class T(unittest.TestCase):
    def setUp(s):
        s._env={k:os.environ.pop(k) for k in list(os.environ) if k.startswith('AMI_')}
    def tearDown(s):
        for k in list(os.environ):
            if k.startswith('AMI_'):os.environ.pop(k)
        os.environ.update(s._env)
    def test_ami_defaults(s):
        os.environ['AMI_NAME']='Ami'
        s.assertEqual(ha.name(),'Ami');s.assertEqual(ha.peers(),{'adam'})
        s.assertIn('Amni-AI',ha.model_line());s.assertIn('not in the cloud',ha.model_line());s.assertNotIn('Llama 3',ha.model_line());os.environ['AMI_MODEL_LINE']='You run on UniqueAmiModel';s.assertIn('UniqueAmiModel',ha.model_line());os.environ.pop('AMI_MODEL_LINE',None)
        h=FakeH('Ami',10);m={'user_id':7,'username':'sn0wdrift','content':'@Ami hello','replyContext':{}}
        s.assertTrue(ha.addressed(h,m))
        s.assertFalse(ha.addressed(h,{'user_id':7,'username':'sn0wdrift','content':'@Adam hello','replyContext':{}}))
        s.assertFalse(ha.from_peer(m));s.assertTrue(ha.from_peer({'username':'Adam','content':'@Ami hi'}))
        s.assertTrue(ha.addressed(h,{'user_id':1101,'username':'Adam','content':'@Ami I agree','replyContext':{}}));s.assertFalse(ha.addressed(h,{'user_id':1101,'username':'Adam','content':'I agree','replyContext':{}}))
    def test_adam_defaults(s):
        os.environ['AMI_NAME']='Adam'
        s.assertEqual(ha.name(),'Adam');s.assertEqual(ha.peers(),{'ami'})
        os.environ['AMNI_GGUF_URL']='http://127.0.0.1:8807';s.assertIn('Amni-AI',ha.model_line());s.assertIn('not in the cloud',ha.model_line());s.assertNotIn('Bonsai',ha.model_line());os.environ['AMI_MODEL_LINE']='You run on UniqueAdamModel';s.assertIn('UniqueAdamModel',ha.model_line());os.environ.pop('AMI_MODEL_LINE',None);os.environ.pop('AMNI_GGUF_URL',None)
        h=FakeH('Adam',1101)
        s.assertTrue(ha.addressed(h,{'user_id':7,'username':'sn0wdrift','content':'@Adam hello','replyContext':{}}))
        s.assertTrue(ha.addressed(h,{'user_id':7,'username':'sn0wdrift','content':'Adam, is the wheel fair?','replyContext':{}}))
        s.assertFalse(ha.addressed(h,{'user_id':7,'username':'sn0wdrift','content':'@Ami hello','replyContext':{}}))
        s.assertFalse(ha.addressed(h,{'user_id':10,'username':'Ami','content':'@Adam the wheel looks fair','replyContext':{}}))
        s.assertTrue(ha.addressed(h,{'user_id':7,'username':'sn0wdrift','content':'thanks','reply_to':5,'replyContext':{'user_id':1101}}))
        h.mine.add(9);s.assertTrue(ha.addressed(h,{'user_id':7,'username':'sn0wdrift','content':'thanks','reply_to':9,'replyContext':{}}))
        s.assertFalse(ha.addressed(h,{'user_id':7,'username':'sn0wdrift','content':'thanks','reply_to':8,'replyContext':{}}))
    def test_no_bot_loop(s):
        os.environ['AMI_NAME']='Adam'
        h=FakeH('Adam',1101)
        s.assertTrue(ha.addressed(h,{'user_id':99,'username':'Ami','content':'@Adam ping','replyContext':{'user_id':1101},'reply_to':1}));s.assertFalse(ha.addressed(h,{'user_id':99,'username':'Ami','content':'no mention','replyContext':{},'reply_to':1}))
        os.environ['AMI_NAME']='Ami'
        h=FakeH('Ami',99)
        s.assertTrue(ha.addressed(h,{'user_id':1101,'username':'Adam','content':'@Ami pong','replyContext':{'user_id':99},'reply_to':2}))
    def test_copied_rejects_peer_wording(self):
        adam='Here are three ways to improve Havoc and my top 3 suggestions:\n\n1. Add dynamic difficulty scaling – Adjust bet amounts based on player win/loss history to keep sessions engaging without overwhelming new players.\n2. Richer reward tiers – Add more mid-tier prizes so sessions feel rewarding without waiting on the jackpot.\n3. UI/UX clarity – Label every slice outcome in plain language so players can see the odds at a glance.'
        bad='VERDICT: The code matches the developer comments. Here are three ways to improve Havoc and my top 3 suggestions: 1. Add dynamic difficulty scaling – Adjust bet amounts based on player win/loss history to keep sessions engaging without overwhelming new players. 2. Richer reward tiers – Add more mid-tier prizes so sessions feel rewarding without waiting on the jackpot. 3. UI/UX clarity – Label every slice outcome in plain language so players can see the odds at a glance.'
        own='Here is a Helium port of the wheel tables. Three changes from the code itself: the wild options should share one struct, cash amounts should live in one list, and spin-again should have a cap so a streak cannot loop forever.'
        self.assertTrue(ha.copied(bad,[adam]));self.assertFalse(ha.copied(own,[adam]));self.assertTrue(ha.copied(bad,[bad]))
    def test_rewrite_request_does_not_arm_fairness(self):
        from amni.serve import fairness as fa
        content='Can you rewrite it in helium and propose 3 improvements'
        rcc='VERDICT: The code matches the developer comments. Every slice lands about 5% and the house edge is 0% after a simulation of the odds and the RNG.'
        self.assertFalse(fa.wants(content));self.assertTrue(fa.wants(rcc));self.assertFalse(fa.wants(content) and fa.wants(rcc))
    def test_unseen_skips_new_helium_blocks(self):
        from amni.serve import fetch_cache as fc
        fc.SEEN[:]=['const WHEELS = { free: [] }']
        a='Here is a port:\n```helium\nfn main() {\n\tprint("hello wheel");\n}\n```\n'
        self.assertTrue(fc.unseen(a,''));self.assertFalse(fc.unseen(a,'',skip=('helium','amni')))
    def test_port_src_loads_wheel(self):
        src=ha.port_src('Can you rewrite the wheel.js in helium','fd689b3b')
        self.assertIn('export const WHEELS',src);self.assertIn('src/wheel.js',src.split(':',1)[0].replace('\\','/'))
if __name__=='__main__':unittest.main()
