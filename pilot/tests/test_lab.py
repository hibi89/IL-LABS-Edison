import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from copy import deepcopy
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common import ROOT,read,read_rows
from paired import keyed,compare,stats,breakdown,score_folder
from replay import replay,evaluate
from run import validate
from policies import adjustment,receipt_adapter
from candidate import propose
from html.parser import HTMLParser
from report import render
import shutil

class LabChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=ROOT/'frozen/v1'
        cls.plan=read(ROOT/'design/plan.json')
        cls.pairs=[read_rows(cls.base/(k+'.jsonl')) for k in ('inputs','truth','A','B')]
        cls.seq=read_rows(cls.base/'forecasts.jsonl')[300:600]
        cls.labels=keyed(read_rows(cls.base/'outcomes.jsonl'))

    def test_original_payloads_match(self):
        rows=compare(*self.pairs)
        self.assertEqual(len(rows),104)
        s=breakdown(rows)
        self.assertEqual(s['stable']['same_ok'],32)
        self.assertEqual(s['attempt']['win'],32)
        self.assertEqual(s['unlinked']['loss'],3)
        self.assertEqual(s['linked']['win'],4)

    def test_order_independent(self):
        p=self.pairs
        self.assertEqual(compare(*p),compare(p[0],p[1][::-1],p[2][::-1],p[3]))

    def test_bad_samples_rejected(self):
        for case in ['missing','extra','dup','hash','empty','edited']:
            p=deepcopy(self.pairs)
            if case=='missing':p[3].pop()
            if case=='extra':p[3].append(dict(p[3][0],id='unseen'))
            if case=='dup':p[1].append(p[1][0])
            if case=='hash':p[2][0]['input_hash']='wrong'
            if case=='empty':p[3][0]['value']=''
            if case=='edited':p[0][0]['payload']['events'][0]['units']=888
            with self.assertRaises(ValueError,msg=case):compare(*p)

    def test_manifest(self):
        for v in [1,2]:
            validate(ROOT/f'frozen/v{v}',ROOT/('design/plan2.json' if v==2 else 'design/plan.json'))
        with TemporaryDirectory() as folder:
            tmp=Path(folder)/'bad'
            shutil.copytree(self.base,tmp)
            (tmp/'A.jsonl').write_text('{}')
            with self.assertRaises(ValueError):validate(tmp,ROOT/'design/plan.json')

    def test_history(self):
        data=replay(self.seq,self.labels,'return',self.plan['policy'])
        for item in data:
            self.assertTrue(item['last_disclosed'] is None or item['last_disclosed']<item['at'])
            self.assertEqual(item['n_history'],sum(r['visible'] is not None and r['visible']<item['at'] for r in data))

    def test_leakage(self):
        before=replay(self.seq,self.labels,'steady',self.plan['policy'])
        changed=deepcopy(self.labels)
        t=self.seq[100]['at']
        for r in changed.values():
            if r['visible'] is not None and r['visible']>=t:r['actual']+=1000
        after=replay(self.seq,changed,'steady',self.plan['policy'])
        for arm in 'ASBC':
            self.assertEqual([x[arm] for x in before[:101]],[x[arm] for x in after[:101]])
        self.assertNotEqual(before[-1]['B'],after[-1]['B'])

    def test_missing_and_equal_release(self):
        seq=self.seq[:4]
        y={r['id']:dict(actual=None,visible=None) for r in seq}
        y[seq[0]['id']]=dict(actual=2,visible=seq[1]['at'])
        out=replay(seq,y,'steady',self.plan['policy'])
        self.assertEqual([r['n_history'] for r in out],[0,0,1,1])
        y[seq[0]['id']]['visible']=seq[0]['at']
        with self.assertRaises(ValueError):replay(seq,y,'steady',self.plan['policy'])

    def test_policies(self):
        c=self.plan['policy']
        self.assertEqual(adjustment([12]*19,c),(0,0))
        self.assertEqual(adjustment([12]*20,c),(10,10))
        self.assertEqual(adjustment([-13]*20,c),(-10,-10))
        self.assertEqual(adjustment([10]*10+[-6]*10,c),(2,0))
        self.assertEqual(receipt_adapter({'id_scope':'unexpected'},lambda x:1),'HOLD')

    def test_ambiguity_is_preserved(self):
        payloads=keyed(self.pairs[0])
        y=keyed(self.pairs[1])
        k1,k2='CALL-unknown','CALL-unlinked-confirm'
        self.assertEqual(payloads[k1]['payload'],payloads[k2]['payload'])
        self.assertNotEqual(y[k1]['value'],y[k2]['value'])

    def test_separate_batches_and_report(self):
        plan2=read(ROOT/'design/plan2.json')
        self.assertFalse(set(plan2['evaluation_seeds'])&set(self.plan['evaluation_seeds']))
        for plan in [self.plan,plan2]:
            src=ROOT/'frozen'/('v'+str(plan['version']))
            res,raw=evaluate(src,plan)
            self.assertEqual(len(raw),14400)
            self.assertEqual(round(res['control']['delayed']['mae'],4),7.8341)
            self.assertEqual(res['control']['delayed']['under5'],274)
            for x in res['overall'].values():self.assertEqual(x['n']+x['pending'],2400)
            if plan['version']==2:
                self.assertEqual(res['overall']['special']['C']['over5'],3)
                self.assertGreater(res['overall']['wave']['C']['mae'],res['overall']['wave']['B']['mae'])
            else:self.assertNotIn('C',res['overall']['special'])

if __name__=='__main__':unittest.main()
