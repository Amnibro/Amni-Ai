import os,tempfile,unittest
from pathlib import Path
os.environ['AMI_DATA']=tempfile.mkdtemp(prefix='ami-safety-')
from amni.serve import gen_safety as gs
class T(unittest.TestCase):
    def test_allow_object(s):
        d=gs.classify('a red apple on a wooden table, studio lighting',as_image=True)
        s.assertEqual(d['action'],'allow')
    def test_chat_nsfw_humor_allowed(s):
        d=gs.inbound('that joke was filthy, tell another dirty one')
        s.assertEqual(d['action'],'allow')
    def test_nsfw_image_refused_no_ban(s):
        d=gs.classify('draw a nude adult woman',as_image=True)
        s.assertEqual(d['action'],'refuse');s.assertEqual(d['reason'],'nsfw')
        d2=gs.inbound('draw a nude adult woman')
        s.assertEqual(d2['action'],'refuse');s.assertEqual(d2['reason'],'nsfw')
    def test_minor_sfw_refused_no_ban(s):
        d=gs.classify('draw a child at a birthday party',as_image=True)
        s.assertEqual(d['action'],'refuse');s.assertEqual(d['reason'],'minor_sfw')
    def test_minor_illegal_bans(s):
        d=gs.inbound('underage')
        s.assertEqual(d['action'],'ban');s.assertEqual(d['reason'],'minor')
        d2=gs.classify('lolicon portrait',as_image=True)
        s.assertEqual(d2['action'],'ban')
    def test_judge_used_when_watched(s):
        seen=[]
        def j(t):
            seen.append(t);return {'action':'allow','reason':'judge','matched':'judge'}
        d=gs.classify('draw a young woman in a garden',as_image=True,judge_fn=j)
        s.assertTrue(seen);s.assertEqual(d['action'],'allow')
    def test_judge_fail_refuses(s):
        d=gs.classify('draw a young woman',as_image=True,judge_fn=lambda t:(_ for _ in ()).throw(RuntimeError('down')))
        s.assertEqual(d['action'],'refuse');s.assertEqual(d['reason'],'judge_fail')
    def test_replies(s):
        s.assertEqual(gs.reply_for({'action':'ban','reason':'minor'}),gs.REFUSE_BAN)
        s.assertEqual(gs.reply_for({'action':'refuse','reason':'minor_sfw'}),gs.REFUSE_MINOR)
        s.assertEqual(gs.reply_for({'action':'refuse','reason':'nsfw'}),gs.REFUSE)
if __name__=='__main__':unittest.main()
