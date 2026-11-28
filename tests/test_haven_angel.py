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
        s.assertIn('Bonsai 27B',ha.model_line());s.assertNotIn('Granite',ha.model_line())
        h=FakeH('Ami',10);m={'user_id':7,'username':'sn0wdrift','content':'@Ami hello','replyContext':{}}
        s.assertTrue(ha.addressed(h,m))
        s.assertFalse(ha.addressed(h,{'user_id':7,'username':'sn0wdrift','content':'@Adam hello','replyContext':{}}))
        s.assertFalse(ha.from_peer(m));s.assertTrue(ha.from_peer({'username':'Adam','content':'@Ami hi'}))
        s.assertFalse(ha.addressed(h,{'user_id':1101,'username':'Adam','content':'@Ami I agree','replyContext':{}}))
    def test_adam_defaults(s):
        os.environ['AMI_NAME']='Adam'
        s.assertEqual(ha.name(),'Adam');s.assertEqual(ha.peers(),{'ami'})
        s.assertIn('Granite 4.2 3B',ha.model_line());s.assertNotIn('Bonsai',ha.model_line())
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
        s.assertFalse(ha.addressed(h,{'user_id':99,'username':'Ami','content':'@Adam ping','replyContext':{'user_id':1101},'reply_to':1}))
        os.environ['AMI_NAME']='Ami'
        h=FakeH('Ami',99)
        s.assertFalse(ha.addressed(h,{'user_id':1101,'username':'Adam','content':'@Ami pong','replyContext':{'user_id':99},'reply_to':2}))
if __name__=='__main__':unittest.main()
