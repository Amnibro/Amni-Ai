import os,tempfile,unittest
from pathlib import Path
from amni.serve import haven_ami as ha,kb_tools as kb
class T(unittest.TestCase):
    def test_wants_host_and_run(self):
        self.assertTrue(kb.wants_host('how can @sn0wdrift host a haven server?'))
        self.assertTrue(kb.wants_host('I just want to run Haven for me and my friends'))
        self.assertFalse(kb.wants_host('how do I self-host Ami?'))
        self.assertTrue(kb.wants_run('can you run this python script in the sandbox'))
        self.assertFalse(kb.wants_run('I just want to run Haven for me and my friends'))
    def test_cache_ignores_unnamed_repos(self):
        fi='- wheel.js (https://github.com/Bo0sted/Havoc/blob/main/wheel.js, 12 chars, fetched 22:00)'
        self.assertEqual(kb.cache_lines('how can sn0wdrift host a haven server?',fi),'')
        self.assertIn('Havoc',kb.cache_lines('how do I set up Havoc',fi))
        self.assertFalse(kb.named('host a haven server','https://github.com/Bo0sted/Havoc'))
        self.assertTrue(kb.named('set up Havoc','https://github.com/Bo0sted/Havoc'))
    def test_haven_host_retrieval(self):
        t=kb.docs('how can sn0wdrift host a haven server?').lower()
        self.assertIn('github.com/ancsemi/haven',t)
        self.assertIn('docker run',t)
        self.assertIn('start haven.bat',t)
        self.assertIn('start.sh',t)
        self.assertIn('localhost:3000',t)
        self.assertIn('admin',t)
        self.assertIn('haven is not havoc',t)
        self.assertNotIn('jwt_secret',t)
        self.assertNotIn('havoc.service',t)
        self.assertNotIn('manager.sh',t)
    def test_system_for_uses_kb_not_full_packs(self):
        os.environ['AMI_NAME']='Ami'
        s=ha.system_for('how can sn0wdrift host a haven server?')
        self.assertIn('github.com/ancsemi/Haven',s)
        self.assertIn('docker run',s)
        self.assertNotIn('HOW SOMEONE CAN SELF-HOST AMI',s)
        self.assertNotIn('havoc.service',s)
        hi=ha.system_for('hi')
        self.assertNotIn('ABOUT YOUR PLATFORM',hi)
        self.assertLess(len(hi),len(s))
    def test_token_savings(self):
        hi=kb.savings('hi','Ami');he=kb.savings('write a helium hello world','Ami');host=kb.savings('how can sn0wdrift host a haven server?','Ami')
        self.assertGreater(hi['saved_tokens'],250)
        self.assertGreater(he['saved_tokens'],0)
        self.assertGreater(host['new_chars'],1000)
        self.assertIn('ancsemi/Haven',kb.docs('how can sn0wdrift host a haven server?'))
    def test_mention_still_gets_haven_pack(self):
        for q in ("@Adam how can @sn0wdrift host a haven server?","@Ami how can @sn0wdrift host a haven server?"):
            d=kb.docs(q)
            self.assertIn("docker run",d);self.assertIn("github.com/ancsemi/Haven",d);self.assertNotIn("HOW SOMEONE CAN SELF-HOST AMI",d)
    def test_docs_keeps_own_facts(self):
        import os
        os.environ['AMI_NAME']='Adam'
        t=kb.docs('who are you').lower()
        self.assertIn('adam_facts.md',t);self.assertNotIn('you are ami',t);self.assertNotIn('ami_facts.md',t);self.assertNotIn('9060',t)
        os.environ['AMI_NAME']='Ami'
        t=kb.docs('who are you').lower()
        self.assertIn('ami_facts.md',t);self.assertNotIn('you are adam',t);self.assertNotIn('adam_facts.md',t)
    def test_seed_shipped(self):
        self.assertTrue((kb.shipped()/'index.json').is_file())
        with tempfile.TemporaryDirectory() as d:
            kb.seed(d)
            self.assertTrue((Path(d)/'index.json').is_file())
if __name__=='__main__':unittest.main()
