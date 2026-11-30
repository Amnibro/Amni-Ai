import time,unittest
from types import SimpleNamespace
from amni.serve import haven_ami as ha
ERR="Links to weather.com aren't allowed here (domain is not on the allowlist)."
POLICY={'enabled':True,'mode':'allowlist','allow':[{'domain':'github.com','includeSubdomains':True},{'domain':'haven.moviethingy.xyz','includeSubdomains':True}],'deny':[]}
class FakeHaven(ha.Haven):
    def __init__(s,fails=None,policy=None):
        s.c={};s.url='https://haven.moviethingy.xyz';s.me={'id':1};s.chans=[{'name':'gen','code':'fd689b3b'}];s.box={};s.cv=__import__('threading').Condition();s.mine=set();s.on_message=None;s.sio=SimpleNamespace(emit=s._emit,connected=True);s.policy=policy if policy is not None else {};s._blocked={};s.fails=list(fails or []);s.payloads=[];s.events=[]
    def channel(s,name):return s.chans[0]
    def connect(s):return s
    def _load_policy(s):return
    def _emit(s,ev,data=None):
        s.events.append((ev,data))
        if ev!='send-message':return
        s.payloads.append(data['content'])
        err=s.fails.pop(0) if s.fails else None
        (s._put('err',err) if err else s._put('sent:'+data['code'],{'id':7,'reply_to':data.get('replyTo')}))
class T(unittest.TestCase):
    def test_blocked_host(s):
        s.assertEqual(ha.blocked_host(TimeoutError('Haven did not answer sent:fd689b3b ('+ERR+')')),'weather.com')
        s.assertEqual(ha.blocked_host(ERR),'weather.com')
        s.assertEqual(ha.blocked_host({'message':ERR}),'weather.com')
        s.assertEqual(ha.blocked_host('timeout'),'')
    def test_scrub_defangs_blocked_keeps_others(s):
        out=ha.scrub('See https://weather.com/today and https://github.com/foo',{'weather.com'})
        s.assertIn('weather . com/today',out)
        s.assertIn('https://github.com/foo',out)
        s.assertNotIn('https://weather.com',out)
        s.assertNotIn('weather[.]com',out)
    def test_scrub_keeps_markdown_label(s):
        s.assertEqual(ha.scrub('Check [the forecast](https://weather.com/today) now',{'weather.com'}),'Check the forecast now')
    def test_scrub_policy_allowlist(s):
        out=ha.scrub('https://weather.com/x vs https://github.com/a',set(),POLICY)
        s.assertIn('weather . com/x',out)
        s.assertIn('https://github.com/a',out)
    def test_scrub_keeps_uploads(s):
        t='pic\n/uploads/ami.png\nhttps://haven.moviethingy.xyz/uploads/ami.png'
        s.assertEqual(ha.scrub(t,set(),POLICY,all_urls=True,keep_hosts={'haven.moviethingy.xyz'}),t)
    def test_chunks_stay_1900(s):
        s.assertEqual(ha.chunks.__defaults__,(1900,))
        parts=ha.chunks('\n'.join(['ok']*2000))
        s.assertGreater(len(parts),1)
        s.assertTrue(all(len(p)<=1900 for p in parts))
    def test_post_retries_defanged_after_allowlist_rejection(s):
        h=FakeHaven(fails=[ERR]);t0=time.monotonic()
        r=h.post('gen','It is 12C at https://weather.com/today')
        s.assertTrue(r['ok']);s.assertEqual(len(h.payloads),2)
        s.assertIn('https://weather.com/today',h.payloads[0])
        s.assertIn('weather . com/today',h.payloads[1])
        s.assertNotIn('https://weather.com',h.payloads[1])
        s.assertLess(time.monotonic()-t0,2)
        s.assertIn('weather.com',h._blocked['fd689b3b'])
    def test_post_strips_all_urls_if_retry_still_fails(s):
        h=FakeHaven(fails=[ERR,ERR])
        h.post('gen','See https://weather.com/today and https://github.com/foo')
        s.assertEqual(len(h.payloads),3)
        s.assertIn('weather . com/today',h.payloads[1])
        s.assertIn('https://github.com/foo',h.payloads[1])
        s.assertNotIn('https://',h.payloads[2])
        s.assertNotIn('github.com',h.payloads[2])
        s.assertIn('weather . com/today',h.payloads[2])
    def test_post_prescripts_cached_domain(s):
        h=FakeHaven();h._blocked['fd689b3b']={'weather.com'}
        h.post('gen','https://weather.com/today is rainy')
        s.assertEqual(len(h.payloads),1)
        s.assertIn('weather . com/today',h.payloads[0])
        s.assertNotIn('https://weather.com',h.payloads[0])
    def test_post_policy_prestrips(s):
        h=FakeHaven(policy=POLICY)
        h.post('gen','https://weather.com/today is rainy')
        s.assertEqual(len(h.payloads),1)
        s.assertIn('weather . com/today',h.payloads[0])
    def test_non_allowlist_error_is_not_retried(s):
        h=FakeHaven(fails=['rate limited'])
        with s.assertRaises(TimeoutError):h.post('gen','hello https://weather.com/x')
        s.assertEqual(len(h.payloads),1)
if __name__=='__main__':unittest.main()
