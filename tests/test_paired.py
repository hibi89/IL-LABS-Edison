"""Dependency-free regressions for source-independent decisions and added arms."""
from pathlib import Path
import importlib.util, unittest, tempfile, subprocess, sys, json, random
from lab.evidence import check,validate_pairs

root=Path(__file__).resolve().parents[1]

def load(name):
    path=root/'native'/name/'adapter.py'
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class Paired(unittest.TestCase):
    def test_approval(self):
        lane=load('03-approval')
        data=list(lane.generate(random.Random(42)))
        got=list(lane.policy([p for _,p,_ in data],'C',{}))
        for (k,p,y),r in zip(data,got):
            self.assertEqual(r['value'],y,k)
            self.assertLessEqual(r['trace'][2][-1],1)
        self.assertEqual(next(r['value'] for (k,_,_),r in zip(data,got) if k=='pay-late'),'DENY')

    def test_artifacts_and_extra_arms(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'trial'
            entry=json.loads((root/'suite.json').read_text(encoding='utf8'))[2]
            subprocess.run([sys.executable,'-B',root/'native/03-approval/adapter.py',
                           '--out',out,'--run-id','qa'],check=True,capture_output=True)
            self.assertEqual(check(out/'manifest.json',entry)['state'],'READY_FOR_REVIEW')
            arms=json.loads((out/'limits.json').read_text())['arms']
            validate_pairs(out/'inputs.jsonl',out/'additional.jsonl',{a:arms[a] for a in ['C','claims','rules']})

    def test_retrieved_conflict_and_access(self):
        lane=load('02-rag')
        for _,p,y in lane.generate(random.Random(35)):
            docs=[d for d in p['docs'] if d['access']=='org1']
            self.assertEqual(lane.decide(p,docs,'C')[0],y)
            self.assertEqual(lane.decide(p,[],'C')[0],'HOLD')

    def test_supplier_race(self):
        lane=load('01-recovery')
        rows=list(lane.generate(random.Random(91)))
        self.assertEqual(rows[8][1]['race'],True)
        self.assertEqual(rows[13][2],66)
        self.assertEqual(rows[14][2],56)
        self.assertTrue(all(p['crash'] for _,p,_ in rows[20:]))
