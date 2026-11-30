import os,tempfile,threading,unittest,http.server
from pathlib import Path
from urllib.parse import urlparse
from amni.serve.code_safety import ssrf_check,safe_urlopen,_ssrf_resolve,_BLOCK_PORTS
from amni.serve.server_tools import image_read,_remote_image_url
from amni.serve.widgets import _safe_get
BLOCK=[
    'http://127.0.0.1/','http://127.0.0.1:8797/','http://localhost/','http://localhost:8807/',
    'http://169.254.169.254/latest/meta-data/','http://[::1]/','http://[::1]:8777/','file:///etc/passwd',
    'ftp://example.com/file','http://0.0.0.0/','http://10.0.0.1/','http://172.16.0.1/','http://192.168.0.7/',
    'http://192.168.0.7:7877/','http://100.64.0.1/','http://100.114.40.251/','http://[::ffff:127.0.0.1]/',
    'http://[::ffff:192.168.0.7]/','http://[::ffff:100.114.40.251]/','http://[fc00::1]/','http://[fd12:3456::1]/',
    'http://[fe80::1]/','https://example.com:8797/','https://example.com:8798/','https://example.com:8807/',
    'https://example.com:8777/','https://example.com:7877/','http://2130706433/','http://0x7f000001/','http://127.1/',
    'http://[64:ff9b::c0a8:7]/','http://[2002:c0a8:0007::1]/'
]
ALLOW=['https://example.com/','http://example.com/','https://example.com:443/','https://example.com:8443/']
LOCAL=['file:///etc/passwd','file:///home/anmire/.ssh/id_rsa','/etc/passwd','/home/anmire/.ssh/id_rsa','C:\\Windows\\x.png','ftp://example.com/a.png','data:image/png;base64,AAAA','/uploads/../etc/passwd']
class Ssrf(unittest.TestCase):
    def test_blocks(s):
        for url in BLOCK:
            ok,why=ssrf_check(url);s.assertFalse(ok,url);s.assertTrue(why,url)
    def test_allows_public(s):
        for url in ALLOW:
            ok,why=ssrf_check(url);s.assertTrue(ok,f'{url}: {why}')
    def test_blocked_ports(s):
        s.assertEqual(_BLOCK_PORTS,{7877,8777,8797,8798,8807})
        for p in _BLOCK_PORTS:
            ok,why=ssrf_check(f'https://example.com:{p}/');s.assertFalse(ok);s.assertIn('port',why)
    def test_cgnat_and_mapped(s):
        for url in ('http://100.114.40.251/','http://[::ffff:100.114.40.251]/','http://[::ffff:192.168.0.7]/'):
            ok,why=ssrf_check(url);s.assertFalse(ok);s.assertIn('blocked',why)
    def test_safe_urlopen_blocks_file(s):
        with s.assertRaises(OSError) as e:safe_urlopen('file:///etc/passwd')
        s.assertIn('ssrf_blocked',str(e.exception))
    def test_safe_urlopen_rechecks_redirect(s):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(h):
                h.send_response(302);h.send_header('Location','http://127.0.0.1:8797/secret');h.end_headers()
            def log_message(h,*a):pass
        srv=http.server.HTTPServer(('127.0.0.1',0),H);port=srv.server_address[1]
        threading.Thread(target=srv.handle_request,daemon=True).start()
        import amni.serve.code_safety as cs
        real=cs._ssrf_resolve
        def wrap(url):
            p=urlparse(url)
            if p.hostname in ('127.0.0.1','localhost') and p.port==port:return (True,'','127.0.0.1')
            return real(url)
        cs._ssrf_resolve=wrap
        try:
            with s.assertRaises(OSError) as e:safe_urlopen(f'http://127.0.0.1:{port}/')
            s.assertIn('ssrf_blocked',str(e.exception))
        finally:
            cs._ssrf_resolve=real;srv.server_close()
    def test_safe_urlopen_pins_public_ip(s):
        ok,why,ip=_ssrf_resolve('https://example.com/')
        s.assertTrue(ok);s.assertTrue(ip);s.assertFalse(why)
    def test_image_read_rejects_local(s):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'secret.png';f.write_bytes(b'SECRETTOKEN')
            for url in LOCAL+[str(f)]:
                r=image_read(url)
                s.assertTrue(r.startswith('image_read failed:'),url)
                s.assertNotIn('SECRETTOKEN',r)
                with s.assertRaises(ValueError):
                    _remote_image_url(url)
    def test_image_read_allows_https_and_uploads(s):
        s.assertEqual(_remote_image_url('https://i.imgur.com/x.png'),'https://i.imgur.com/x.png')
        s.assertEqual(_remote_image_url('/uploads/ami.png'),'/uploads/ami.png')
        s.assertEqual(_remote_image_url('/uploads/user/ami.webp'),'/uploads/user/ami.webp')
    def test_widget_fetch_blocks_loopback(s):
        r=_safe_get('http://127.0.0.1:8797/')
        s.assertTrue(r and r.get('_error') and 'ssrf_blocked' in r['_error'])
    def test_allow_private_env_still_blocks_service_ports(s):
        old=os.environ.get('AMNI_ALLOW_PRIVATE_FETCH')
        os.environ['AMNI_ALLOW_PRIVATE_FETCH']='1'
        try:
            ok,why=ssrf_check('https://example.com:8797/')
            s.assertFalse(ok);s.assertIn('port',why)
        finally:
            if old is None:os.environ.pop('AMNI_ALLOW_PRIVATE_FETCH',None)
            else:os.environ['AMNI_ALLOW_PRIVATE_FETCH']=old
if __name__=='__main__':unittest.main()
