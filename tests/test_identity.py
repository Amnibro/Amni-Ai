import json,os,tempfile,unittest
os.environ.setdefault('AMI_NAME','Adam');os.environ.setdefault('AMI_PEERS','Ami,Adam')
from amni.serve import ami_self as sl,haven_ami as ha
class T(unittest.TestCase):
    def test_bare_strips_own_mention(s):
        s.assertEqual(ha.bare('@Adam test','Adam'),'test')
        s.assertEqual(ha.bare('@Adam, hello there','Adam'),'hello there')
        s.assertEqual(ha.bare('@Ami go fish','Ami'),'go fish')
        s.assertIn('@Ami',ha.bare('@Adam and @Ami hi','Adam'))
    def test_speaker_from_author(s):
        s.assertEqual(ha.speaker({'username':'Amnibro','content':'@Adam test'}),'Amnibro')
        s.assertEqual(ha.speaker({'user':'sn0wdrift'}),'sn0wdrift')
    def test_bind_fixes_greeting_and_peer(s):
        s.assertEqual(ha.bind('Hi Adam! How can I help you today?','Adam','Amnibro'),'Hi Amnibro! How can I help you today?')
        a=ha.bind("I'm Ami, Amni-AI running locally.",'Adam','Amnibro')
        s.assertTrue(a.startswith('I am Adam'));s.assertNotIn("I'm Ami",a)
        s.assertEqual(ha.bind("You're right, I am Adam.",'Adam','Amnibro'),"You're right, I am Adam.")
        s.assertEqual(ha.bind("I am not Ami, I am Adam.",'Adam','Amnibro'),"I am not Ami, I am Adam.")
    def test_persona_is_own_name(s):
        os.environ['AMI_NAME']='Adam'
        p=ha.persona()
        s.assertIn('You are Adam',p);s.assertNotIn('Granite',p);s.assertIn('Address the person by the username',p)
        os.environ['AMI_NAME']='Ami'
        s.assertIn('You are Ami',ha.persona());s.assertNotIn('Granite',ha.persona())
        os.environ['AMI_NAME']='Adam'
    def test_pretty_model_and_gpu(s):
        s.assertEqual(sl.pretty('Ternary-Bonsai-2-9B-Q2_0.gguf'),'Ternary Bonsai 2 9B (Q2_0)')
        s.assertEqual(sl.pretty('Ternary-Bonsai-2.5-27B-Q2_0-mtp.gguf'),'Ternary Bonsai 2.5 27B (Q2_0) MTP')
        d=json.loads(sl.info());s.assertEqual((d.get('gpu') or {}).get('name'),'AMD Radeon RX 7800 XT')
        s.assertNotIn('Granite',d.get('language_model',{}).get('name') or '')
    def test_as_hw_rewrites_stale_and_peer(s):
        os.environ['AMI_NAME']='Adam';os.environ['AMI_PEERS']='Ami,Adam'
        a=ha._as_hw("I'm Ami, running on Granite 3B with an RX 9060 XT.",'yes, who are you')
        s.assertIn('I am Adam',a);s.assertNotIn('Ami,',a.replace('Amni',''));s.assertNotIn('9060',a);s.assertNotIn('Granite',a)
if __name__=='__main__':unittest.main()
