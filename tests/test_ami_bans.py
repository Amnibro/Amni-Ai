import os,stat,subprocess,sys,tempfile,unittest
from pathlib import Path
os.environ['AMI_DATA']=tempfile.mkdtemp(prefix='ami-bans-')
from amni.serve import ami_bans as b
class T(unittest.TestCase):
    def test_ban_list_unban_and_audit(s):
        s.assertFalse(b.blocked('u7'));rec=b.ban('u7','minor','prompt-text','sn0wdrift')
        s.assertTrue(b.blocked('u7'));s.assertEqual(rec['reason'],'minor');s.assertEqual(len(rec['prompt_sha256']),64)
        s.assertEqual(b.ban('u7','minor','other','x')['prompt_sha256'],rec['prompt_sha256'])
        rows=b.listing();s.assertEqual(len(rows),1);s.assertTrue(b.unban('u7'));s.assertFalse(b.blocked('u7'));s.assertFalse(b.unban('u7'))
        bp=b._bp();ap=b._ap()
        s.assertEqual(stat.S_IMODE(bp.stat().st_mode),0o600);s.assertEqual(stat.S_IMODE(ap.stat().st_mode),0o600)
        log=ap.read_text('utf-8');s.assertIn('prompt-text',log);s.assertIn(rec['prompt_sha256'],log);s.assertIn('\tban\tu7\t',log);s.assertIn('\tunban\tu7\t',log)
    def test_cli(s):
        env={**os.environ,'AMI_DATA':os.environ['AMI_DATA']}
        r=subprocess.run([sys.executable,'-m','amni.serve.ami_bans','list'],capture_output=True,text=True,env=env,cwd=str(Path(__file__).resolve().parents[1]))
        s.assertEqual(r.returncode,0)
        b.ban('u8','minor','x','n')
        r=subprocess.run([sys.executable,'-m','amni.serve.ami_bans','list'],capture_output=True,text=True,env=env,cwd=str(Path(__file__).resolve().parents[1]))
        s.assertIn('u8',r.stdout)
        r=subprocess.run([sys.executable,'-m','amni.serve.ami_bans','unban','u8'],capture_output=True,text=True,env=env,cwd=str(Path(__file__).resolve().parents[1]))
        s.assertEqual(r.returncode,0);s.assertIn('Unbanned u8',r.stdout);s.assertFalse(b.blocked('u8'))
if __name__=='__main__':unittest.main()
