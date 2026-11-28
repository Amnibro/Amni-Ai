import unittest
from pathlib import Path
from amni.serve import fairness as fa
HAVOC=Path('/mnt/data/ami-repos/Bo0sted/Havoc/src/wheel.js')
class T(unittest.TestCase):
    def test_strip_keeps_strings_and_regex(self):
        self.assertEqual(fa.strip("const a='//x'; // hi\n/* b\nc */ const r=/a\\/\\//; const c='#ca8a04'; // z\n",'a.js'),"const a='//x';\n\n const r=/a\\/\\//; const c='#ca8a04';\n")
        self.assertEqual(fa.strip("x='#a' # c\n# d\ny=1",'a.py'),"x='#a'\n\ny=1")
    def test_comment_only_quote_is_rejected(self):
        fa.COM.clear();fa.COM.append('// 20 equal slices each, so every slice is exactly 1 in 20')
        self.assertTrue(fa.comment_quotes(['20 equal slices each, so every slice is exactly 1 in 20'],'constwheel=[1,2]'))
        self.assertFalse(fa.comment_quotes(['const wheel = [1, 2, 3, 4, 5, 6]'],'constwheel=[1,2,3,4,5,6]'))
    @unittest.skipUnless(HAVOC.is_file(),'no Havoc clone')
    def test_simulation_matches_exact_odds(self):
        ws={w['wheel']:w for w in fa.run([{'path':'src/wheel.js','code':fa.strip(HAVOC.read_text(),'src/wheel.js')}],'uniform',500000,True)}
        b=ws['WHEELS.bet']
        self.assertTrue(b['spins']>=1000000 and b['uniform'] and b['evExact']==1 and abs(b['ev']-1)<0.01 and abs(b['houseEdge'])<1)
        self.assertTrue(all(abs(f['pct']-5)<0.1 for f in b['freq']) and ws['WHEELS.paid']['prices'][0]['edgePct']>0)
if __name__=='__main__':unittest.main()
