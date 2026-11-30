import threading,time,unittest
from unittest import mock
from amni.serve import haven_ami as ha
class FakeEio:
    def __init__(s):
        s.state='disconnected'
        s._receive_packet=lambda pkt:pkt
class FakeSio:
    def __init__(s,**k):
        s.opts=k;s.connected=False;s.handlers={};s.emitted=[];s.eio=FakeEio();s._reconnect_task=None;s.auth=None
    def on(s,ev,fn=None):
        if fn is not None:s.handlers[ev]=fn;return fn
        def dec(f):s.handlers[ev]=f;return f
        return dec
    def emit(s,ev,data=None):
        s.emitted.append((ev,data))
        if ev=='get-channels' and 'channels-list' in s.handlers:s.handlers['channels-list']([{'name':'Bots','code':'bots'}])
        if ev=='get-link-policy' and 'link-policy' in s.handlers:s.handlers['link-policy']({})
    def connect(s,url,auth=None,**k):
        s.auth=auth() if callable(auth) else auth;s.connected=True;s.eio.state='connected'
        if 'session-info' in s.handlers:s.handlers['session-info']({'id':10,'username':'Ami'})
        if 'connect' in s.handlers:s.handlers['connect']()
    def disconnect(s,reason='transport error'):
        s.connected=False;s.eio.state='disconnected'
        if 'disconnect' in s.handlers:s.handlers['disconnect'](reason)
class Reconnect(unittest.TestCase):
    def setUp(s):
        s.h=ha.Haven({'AMI_HAVEN_URL':'https://example.com','AMI_HAVEN_TOKEN':'t'})
    def tearDown(s):
        for t in threading.enumerate():
            if t.name=='haven-rejoin':t.join(1)
    def _open(s):
        with mock.patch('socketio.Client',FakeSio):s.h._open()
        return s.h
    def test_client_reconnect_settings(s):
        h=s._open()
        s.assertTrue(h.sio.opts['reconnection'])
        s.assertEqual(h.sio.opts['reconnection_attempts'],0)
        s.assertEqual(h.sio.opts['reconnection_delay'],7)
        s.assertEqual(h.sio.opts['reconnection_delay_max'],77)
    def test_connect_uses_auth_callable(s):
        s._open()
        with mock.patch.object(s.h,'token',return_value='tok'):s.h.connect()
        s.assertEqual(s.h.sio.auth,{'token':'tok'})
        s.assertEqual(s.h.me.get('username'),'Ami')
        s.assertEqual(len(s.h.chans),1)
    def test_disconnect_then_reconnect_rejoins(s):
        s._open()
        with mock.patch.object(s.h,'token',return_value='tok'):s.h.connect()
        s.h.sio.emitted.clear()
        s.h.sio.disconnect('transport error')
        s.assertIsNotNone(s.h.down)
        s.h.sio.connect(s.h.url,auth=s.h._auth)
        for _ in range(70):
            if ('get-channels',None) in s.h.sio.emitted and s.h.down is None:break
            time.sleep(0.07)
        s.assertIsNone(s.h.down)
        s.assertIn(('get-channels',None),s.h.sio.emitted)
        s.assertEqual(len(s.h.chans),1)
    def test_connect_keeps_same_client(s):
        s._open();sio=s.h.sio;s.h.sio.connected=False
        with mock.patch.object(s.h,'token',return_value='tok'):s.h.connect()
        s.assertIs(s.h.sio,sio)
    def test_check_exits_after_disconnect_timeout(s):
        s._open();s.h.down=100;s.h.alive=100
        with s.assertRaises(SystemExit) as e:s.h.check(now=100+ha.DOWN)
        s.assertEqual(e.exception.code,1)
    def test_check_exits_after_silence(s):
        s._open();s.h.down=None;s.h.alive=100
        with s.assertRaises(SystemExit) as e:s.h.check(now=100+ha.LIVE)
        s.assertEqual(e.exception.code,1)
    def test_check_ok_when_fresh(s):
        s._open();s.h.down=None;s.h.alive=100;s.h.check(now=100+7)
        s.h.down=100;s.h.check(now=100+7)
    def test_packet_hook_beats(s):
        s._open();s.h.alive=0;s.h.sio.eio._receive_packet('ping');s.assertGreater(s.h.alive,0)
if __name__=='__main__':unittest.main()
