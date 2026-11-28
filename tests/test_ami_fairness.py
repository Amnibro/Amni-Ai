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
    def test_wants_uses_current_message_only(self):
        verdict='VERDICT: The code matches the developer comments. Every slice lands about 5%, the bet wheel house edge is 0%, and the simulation used a million spins to check the odds and the RNG.'
        msg='Can you rewrite it in helium and propose 3 improvements'
        self.assertFalse(fa.wants(msg));self.assertTrue(fa.wants(verdict))
        self.assertFalse(fa.wants('rewrite the RNG in helium'));self.assertFalse(fa.wants('@Adam can you rewrite the wheel.js in helium?'))
        self.assertTrue(fa.wants('is the wheel fair?'));self.assertTrue(fa.wants('what are the odds on the paid wheel?'))
    def test_summary_money_has_no_raw_dollar(self):
        ws=[{'wheel':'WHEELS.paid','spins':1000000,'freq':[{'pct':5.0,'exactPct':5.0},{'pct':5.0,'exactPct':5.0}],'uniform':True,'kind':'cash','evExact':92857.1,'prices':[{'edgePct':35.69,'spin':1,'price':500000}]}]
        s=fa.summary(ws,[],set())
        self.assertIn('USD 928.57',s);self.assertIn('USD 5,000',s);self.assertNotIn('$',s)
        fa.SUM[0]='cash-only EV $928.57 per spin, price $5,000'
        out=fa.finish('ok')
        self.assertIn('\\$928.57',out);self.assertNotRegex(out,r'(?<!\\)\$')
    def test_wants_ignores_quoted_and_reply_chain(self):
        q='> Is it unbalanced? Run a monte carlo simulation and determine the best path to victory\n\nHow do I interact with the Havoc bot'
        self.assertFalse(fa.wants(q));self.assertFalse(fa.wants('Can you please interact with the Havoc bot'))
        self.assertTrue(fa.wants('Is it unbalanced? Run a monte carlo simulation and determine the best path to victory'))
if __name__=='__main__':unittest.main()
