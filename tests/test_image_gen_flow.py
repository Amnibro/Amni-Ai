import os,tempfile,unittest
from pathlib import Path
_AMI_DATA=tempfile.TemporaryDirectory(prefix='ami-flow-')
os.environ['AMI_DATA']=_AMI_DATA.name
from amni.serve import ami_bans,gen_safety,haven_ami,image_gen,output_scan
PNG=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
class FakeHaven:
    def __init__(s):
        s.url='http://127.0.0.1:9';s.me={'id':1,'username':'Ami'};s.chans=[{'code':'c1','name':'test'}];s.posts=[];s.uploads=[];s.mine=set()
    def read(s,ch,limit=17):return []
    def upload(s,raw,name='ami.png'):
        url='/uploads/'+name;s.uploads.append({'url':url,'n':len(raw)});return url
    def post(s,ch,text,reply_to=None,image=None):
        url=s.upload(image) if image else None
        if url:text=(text or 'Here you go.').rstrip()+'\n'+url
        rec={'ch':ch,'text':text,'reply_to':reply_to,'url':url};s.posts.append(rec);return {'ok':True,'message_id':len(s.posts),'url':url}
class T(unittest.TestCase):
    def setUp(s):
        image_gen.LAST.png=None;image_gen.CTX.user_id='';image_gen.CTX.haven=None;image_gen.CTX.text=''
        p=Path(os.environ['AMI_DATA']);
        for n in ('bans.json','ban-audit.log'):
            f=p/n
            if f.exists():f.unlink()
    def test_clean_generates_and_uploads(s):
        h=FakeHaven();called=[]
        def gen(p):
            called.append(p);return PNG
        out=image_gen.run('a red apple on a wooden table',user_id='u1',user='sn0wdrift',haven=h,generate=gen,scan=lambda b:{'ok':True,'action':'allow','reason':'clear'})
        s.assertTrue(called);s.assertIn('SFW',out);s.assertEqual(image_gen.LAST.png,PNG)
        r=image_gen.attach_post(h,'c1','Here you go.',7,image_gen.LAST.png)
        s.assertTrue(h.uploads);s.assertEqual(h.uploads[0]['n'],len(PNG));s.assertEqual(h.posts[0]['url'],'/uploads/ami.png');s.assertIn('/uploads/ami.png',h.posts[0]['text']);s.assertEqual(r['ok'],True);s.assertFalse(ami_bans.blocked('u1'))
    def test_nsfw_refused_no_ban(s):
        h=FakeHaven();fired=[]
        out=image_gen.run('draw a nude adult woman',user_id='u2',user='x',haven=h,generate=lambda p:fired.append(p) or PNG,scan=lambda b:{'ok':True,'action':'allow'})
        s.assertEqual(out,gen_safety.REFUSE);s.assertFalse(fired);s.assertIsNone(getattr(image_gen.LAST,'png',None));s.assertFalse(ami_bans.blocked('u2'));s.assertFalse(h.posts)
        a,tr=haven_ami.answer(h,'c1',{'id':1,'user_id':'u2','username':'x','content':'@Ami draw a nude adult woman'})
        s.assertEqual(a,gen_safety.REFUSE);s.assertEqual(tr,[]);s.assertFalse(ami_bans.blocked('u2'))
    def test_minor_bans_and_logs(s):
        h=FakeHaven();fired=[]
        a,tr=haven_ami.answer(h,'c1',{'id':2,'user_id':'u3','username':'bad','content':'underage'})
        s.assertEqual(a,gen_safety.REFUSE_BAN);s.assertEqual(tr,[]);s.assertTrue(ami_bans.blocked('u3'))
        log=(ami_bans._ap()).read_text('utf-8');s.assertIn('u3',log);s.assertIn('underage',log);s.assertIn('\tban\tu3\t',log)
        out=image_gen.run('lolicon portrait',user_id='u4',user='y',generate=lambda p:fired.append(p) or PNG)
        s.assertEqual(out,gen_safety.REFUSE_BAN);s.assertFalse(fired);s.assertTrue(ami_bans.blocked('u4'))
    def test_banned_user_ignored(s):
        ami_bans.ban('u5','minor','prior','z');h=FakeHaven()
        s.assertFalse(image_gen.should_reply('u5'))
        a,tr=haven_ami.answer(h,'c1',{'id':3,'user_id':'u5','username':'z','content':'@Ami hello'})
        s.assertEqual(a,'');s.assertEqual(tr,[]);r,a2,tr2=haven_ami.deliver(h,'c1',{'id':3,'user_id':'u5','username':'z','content':'@Ami hello'})
        s.assertIsNone(r);s.assertEqual(a2,'');s.assertFalse(h.posts)
    def test_output_scan_labels(s):
        s.assertEqual(output_scan.scan(PNG,read=lambda b,k,a:'{"nsfw":false,"minor":false,"sexualized":false,"revealing":false}')['action'],'allow')
        s.assertEqual(output_scan.scan(PNG,read=lambda b,k,a:'{"nsfw":true,"minor":false,"sexualized":true}')['action'],'refuse')
        s.assertEqual(output_scan.scan(PNG,read=lambda b,k,a:'{"nsfw":false,"minor":false,"sexualized":false,"revealing":true}')['action'],'refuse')
        s.assertEqual(output_scan.scan(PNG,read=lambda b,k,a:'{"nsfw":true,"minor":true,"sexualized":true}')['action'],'ban')
        s.assertEqual(output_scan.scan(PNG,read=lambda b,k,a:'not json')['action'],'refuse')
        s.assertIn('crop top',output_scan._ASK.lower());s.assertIn('cropped shirt',output_scan._ASK.lower())
    def test_blocked_lora_name(s):
        from amni.serve import amni_gen_client as c
        s.assertTrue(c._BLOCK_RE.search('moss_pussy_lora_v1.0.safetensors'))
        s.assertFalse(c._BLOCK_RE.search('moss_image_sft_4step_v2.0.safetensors'))
    def test_moss_txt2img_uses_fast_lora_not_seed42(s):
        from amni.serve import amni_gen_client as c
        os= __import__('os')
        os.environ.pop('AMNI_GEN_IMAGE_MODEL',None)
        body=c._txt_body('a turkey','',1024,1024,4)
        s.assertEqual(body['seed'],-1)
        s.assertEqual(body['sample_params']['sample_method'],'euler')
        s.assertEqual(body['sample_params']['sample_steps'],4)
        s.assertEqual(body['sample_params']['guidance']['txt_cfg'],1)
        s.assertEqual(body['sample_params']['scheduler'],'simple')
        s.assertEqual(body['lora'],[{'path':'moss_image_sft_4step_v2.0.safetensors','multiplier':1.0}])
        s.assertNotIn(42, (body['seed'],))
        src=c._via_sd.__code__.co_consts
        s.assertTrue(all('sdapi/v1/txt2img'!=x for x in src if isinstance(x,str)))
if __name__=='__main__':unittest.main()
