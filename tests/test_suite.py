import hashlib,json,re,sys,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
import run_all as runner
from lab.evidence import check,sha
from lab.examples import cases
from native.pack import save,unfinished

ROOT=runner.ROOT
def dump(p,val):
    p.write_text(json.dumps(val),encoding='utf-8')

class Lab(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir=Path(self.tmp.name)
        self.items=runner.suite()

    def example(self,item,path):
        # Validator fixtures. These exist only inside this temporary test.
        path.mkdir(parents=True,exist_ok=True)
        inputs=path/'index.jsonl'
        row=dict(case_id='fixture',payload_sha256=hashlib.sha256(b'unit-test').hexdigest())
        dump(inputs,row)
        table=path/'scores.jsonl'
        table.write_text(''.join(json.dumps(dict(row,arm=a,outcome='PASS'))+'\n' for a in item['comparison']))
        files={'inputs':inputs.name,'ledger-of-scores':table.name}
        for k in ['environment','limits','regressions']+item['evidence']:
            f=path/(k+'.json')
            dump(f,{'test':True,'kind':k})
            files[k]=f.name
        parts={k:dict(mode=v,version='UNIT-TEST') for k,v in item['required_modes'].items()}
        arms={k:dict(cases=1,failures=0,inputs_sha256=sha(inputs),wall_s=0.) for k in item['comparison']}
        save(path,item,'a'*40,parts,arms,files)
        return path/'manifest.json'

    def test_links(self):
        for md in ROOT.rglob('*.md'):
            if any(s.startswith('.') for s in md.relative_to(ROOT).parts):continue
            for link in re.findall(r'\]\(([^)]+)\)',md.read_text(encoding='utf-8')):
                if not link.startswith(('https://','#')):
                    self.assertTrue((md.parent/link.split('#')[0]).is_file(),(md,link))

    def test_config_and_shapes(self):
        self.assertEqual(len(self.items),7)
        for item in self.items:
            self.assertEqual(list(item['required_modes']),item['combo'])
            p=self.example(item,self.dir/item['id'])
            self.assertEqual(check(p,item)['state'],'READY_FOR_REVIEW')

    def test_absence_and_partial(self):
        p=self.dir/'manifest.json'
        self.assertEqual(check(p,self.items[0])['state'],'NOT_RUN')
        unfinished(self.dir,'01','test','PARTIAL')
        self.assertEqual(check(p,self.items[0])['state'],'PARTIAL')
        with self.assertRaises(FileExistsError):unfinished(self.dir,'01','test')

    def test_bad_manifest(self):
        item=self.items[0];p=self.example(item,self.dir)
        original=p.read_text()
        for variant in ('hash','n','wrong-mode','failing','missing','escape','other','version'):
            d=json.loads(original)
            if variant=='hash':d['arms']['A']['inputs_sha256']='0'*64
            if variant=='n':d['arms']['S']['cases']=2
            if variant=='wrong-mode':d['components']['Waza']['mode']='method-control'
            if variant=='failing':d['arms']['B']['failures']=1
            if variant=='missing':del d['artifacts']['regressions']
            if variant=='escape':d['artifacts']['inputs']['path']='../x'
            if variant=='other':d['id']='02'
            if variant=='version':d['components']['Waza']['version']=' '
            dump(p,d)
            with self.assertRaises(ValueError,msg=variant):check(p,item)

    def test_duplicate_or_missing_score_even_after_rehash(self):
        item=self.items[1];p=self.example(item,self.dir)
        scores=self.dir/'scores.jsonl'
        lines=scores.read_text().splitlines()
        for variant in (lines[:-1],lines+[lines[1]],[lines[0].replace('fixture','another'),*lines[1:]]):
            scores.write_text('\n'.join(variant))
            meta=json.loads(p.read_text())
            meta['artifacts']['ledger-of-scores']['sha256']=sha(scores)
            dump(p,meta)
            with self.assertRaises(ValueError):check(p,item)

    def test_changed_artifact(self):
        item=self.items[0];p=self.example(item,self.dir)
        (self.dir/'limits.json').write_text('changed')
        with self.assertRaises(ValueError):check(p,item)

    def test_public_controls(self):
        catalog=cases()
        self.assertEqual(len(catalog),6)
        for k,items in catalog.items():
            self.assertEqual(len(items),10)
            report,rows=runner.probe(k,items)
            self.assertEqual(len({x['id'] for x in rows}),10)
            self.assertEqual(report['n'],10)
            if k=='06':
                self.assertTrue(report['loss_ids'])
                self.assertLess(report['B'],report['S'])
            else:self.assertEqual(report['B'],10)

    def test_failure_keeps_later_jobs(self):
        bad=self.dir/'evidence/01'
        bad.mkdir(parents=True)
        dump(bad/'manifest.json',{'id':'XX','state':'PASS'})
        self.example(self.items[-1],self.dir/'evidence/07')
        standin={'totals':{'SQL':{},'CALL':{}},'datasets':{'v1':{'control':{}},'v2':{'overall':{}}}}
        with patch.object(runner,'ROOT',self.dir),patch.object(runner,'suite',return_value=self.items),patch.object(runner,'git',return_value=''),patch.object(runner,'pilot',return_value=standin),redirect_stdout(StringIO()):
            (self.dir/'suite.json').write_text('[]')
            self.assertEqual(runner.cli(['--stage','audit','--evidence',str(self.dir/'evidence'),'--id','x']),1)
            d=json.loads((self.dir/'.runs/x/summary.json').read_text(encoding='utf-8'))
            self.assertEqual(d['entries'][0]['native']['state'],'FAIL')
            self.assertEqual(d['entries'][-1]['native']['state'],'READY_FOR_REVIEW')
            self.assertEqual(d['reviewable'],1)
            self.assertEqual(len(d['entries']),7)

if __name__=='__main__':unittest.main()
