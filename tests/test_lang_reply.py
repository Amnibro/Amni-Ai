import unittest
from amni.serve import helium_tools as ht,image_gen,lang_reply as lr
SRC='The Faroe Islands are a self-governing archipelago in the North Atlantic, about 800 km north of Scotland and 1,000 km east of Iceland. They consist of 18 inhabited islands and several uninhabited ones'
class T(unittest.TestCase):
    def test_targets(s):
        s.assertEqual(lr.target('Can you write this in norwegian'),'no')
        s.assertEqual(lr.target('Now chinese'),'zh')
        s.assertEqual(lr.target('Mandarin please'),'zh')
        s.assertEqual(lr.target('Russian please'),'ru')
        s.assertEqual(lr.target('Now japanese'),'ja')
        s.assertEqual(lr.target('in spanish'),'es')
        s.assertIsNone(lr.target('How about helium graphics and wasm'))
        s.assertIsNone(lr.target('@Adam can you draw a dog?'))
    def test_ok_scripts(s):
        s.assertTrue(lr.ok('法罗群岛是北大西洋中一个自治群岛，位于苏格兰以北约800公里、冰岛以东约1000公里。','zh',SRC))
        s.assertFalse(lr.ok(SRC,'zh',SRC))
        s.assertFalse(lr.ok(SRC,'ru','Now chinese'))
        s.assertFalse(lr.ok(SRC,'ru',SRC))
        s.assertTrue(lr.ok('Фарерские острова — самоуправляемый архипелаг в северной Атлантике, примерно в 800 км к северу от Шотландии.','ru',SRC))
        s.assertTrue(lr.ok('Las Islas Feroe son un archipielago autonomo en el Atlantico Norte, a unos 800 km al norte de Escocia.','es',SRC))
        s.assertFalse(lr.ok(SRC,'es',SRC))
        s.assertTrue(lr.ok('フェロー諸島は北大西洋にある自治領であり、スコットランドの北約800キロに位置しています。','ja',SRC))
        s.assertFalse(lr.ok(SRC,'ja',SRC))
    def test_cue_and_fallback(s):
        c=lr.cue('Now chinese',SRC)
        s.assertIn('Chinese',c);s.assertIn(SRC[:40],c)
        def call(ms):return {'choices':[{'message':{'content':SRC}}]}
        s.assertIn("can't reliably",lr.polish([],SRC,'Now chinese',SRC,call).lower())
    def test_clean_and_busy(s):
        s.assertEqual(image_gen.clean("Here's a simple dog drawing:\n\n![dog](https://i.imgur.com/3XJzK9l.png)"),"Here's a simple dog drawing:")
        s.assertNotIn('imgur',image_gen.clean('see https://i.imgur.com/3XJzK9l.png now'))
        image_gen.LAST.png=None;image_gen.LAST.msg='the image GPU is busy; try again later'
        s.assertEqual(image_gen.finish("Here's a simple dog drawing:\n\n![dog](https://i.imgur.com/3XJzK9l.png)",'can you draw a dog?'),'the image GPU is busy; try again later')
        image_gen.LAST.png=b'PNG';image_gen.LAST.msg='Generated a SFW image.'
        s.assertEqual(image_gen.finish("Here's a dog.\n![dog](https://i.imgur.com/3XJzK9l.png)",'@Adam can you draw a dog?'),"Here's a dog.")
    def test_helium_wasm_claims(s):
        q='How about helium graphics and wasm'
        s.assertTrue(ht.wants(q))
        s.assertIn('hc build --web',ht.reference())
        s.assertIn('Amni-Gen is an image generator',ht.reference())
        bad='Helium graphics and WebAssembly are supported in Amni-Gen. For wasm use gold build f.gold -o out.wasm, which Amni-Gen handles automatically.'
        s.assertTrue(ht.verify(bad,q))
        good='WebAssembly is built with `hc build --web app.amni -o app.wasm`. For simple visuals use `import gfx;`. Gold is `gold build f.gold` and writes Helium, not wasm.'
        s.assertFalse(ht.verify(good,q))
if __name__=='__main__':unittest.main()
