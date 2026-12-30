import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
import cycle,lab,fresh,model,archive,engine

class Tests(unittest.TestCase):
    def test_controls(self):
        for t in cycle.TASKS:
            data=cycle.cases(t,23,'blind',128)
            for k in (*cycle.KEYS,'rule'):
                r=cycle.measure(data,k)
                self.assertEqual(r['correct']+r['unsafe']+r['hold'],128)
                self.assertEqual(r['leak'],0)
                if k=='rule':self.assertEqual(r['correct'],128)

    def test_ablation(self):
        x=dict(path='ABA',bill=72,paid=73,approval=2)
        self.assertEqual([cycle.decide(x,k)[0] for k in cycle.ARMS],[True,False,False,False])
        self.assertEqual(cycle.decide(x,'1010')[2],1)
        x.update(paid=72)
        self.assertEqual([cycle.decide(x,k)[0] for k in cycle.ARMS],[True,True,False,False])
        x.update(approval=3)
        self.assertTrue(cycle.decide(x,'1110')[0])

    def test_inheritance(self):
        for task,(a,b) in cycle.freeze(23,128,5).items():
            self.assertEqual(a,cycle.design(task,23,128,5,True,False))
            for i,(h,c) in enumerate(zip(a['history'],b['history'])):
                self.assertIsNone(c['parent'])
                self.assertEqual(h['train'],c['train'])
                self.assertNotEqual(h['train'],h['selection'])
                if i:self.assertEqual(h['parent'],a['history'][i-1]['champion'])
                for p in h['paths']:
                    self.assertEqual(len(set(p['sequence'])),5)
                    self.assertEqual(p['sequence'][0],h['parent'] or '0010')
                    self.assertNotIn('blind',json.dumps(p))
    def test_bounds(self):
        for args in [(-1,128,5),(1,7,5),(1,128,17)]:
            with self.assertRaises(ValueError):cycle.freeze(*args)
    def test_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            def run(action='run',seed=4):return lab.execute(Path(tmp),seed,128,5,action=action)
            root=run('freeze')
            with self.assertRaises(ValueError):run('verify')
            file=run()
            self.assertEqual(file.parent,root)
            stamp=file.stat().st_mtime_ns
            self.assertEqual(run().stat().st_mtime_ns,stamp)
            self.assertNotEqual(run(seed=7),file)
            file.unlink()
            self.assertEqual(run(),file)
            run('verify')
            (root/'evidence.json').write_bytes(b'changed')
            for a in ('verify','run'):
                with self.assertRaises(ValueError):run(a)
    def test_model_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);p=fresh.plan('test')
            def stub(role,batch):
                return dict(role=role,ids=[x['id'] for x in batch],tokens=100,seconds=1,values=[0]*4)
            with patch.object(model,'ask',side_effect=stub):
                (d/'STOP').touch()
                with self.assertRaises(ValueError):fresh.process(d,p,'short',True)
                (d/'STOP').unlink()
                result=fresh.process(d,p,'short',True)
                f=d/'short.jsonl';content=f.read_bytes()
                f.write_bytes(b''.join(content.splitlines(True)[:6]))
                self.assertEqual(result,fresh.process(d,p,'short',True))
                self.assertEqual(content,f.read_bytes())
                f.write_bytes(content+content.splitlines(True)[1])
                with self.assertRaises(ValueError):fresh.process(d,p,'short')
    def test_replay32(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);p=fresh.plan('test')
            data=fresh.samples(p,'short')
            rows=[dict(model=model.NAME,digest='test',cases=data)]
            for role in model.roles:
                for j in range(0,32,4):
                    rows.append(dict(role=role,ids=[x['id'] for x in data[j:j+4]],tokens=1,seconds=1,values=[0]*4))
            f=d/'test.jsonl'
            f.write_text('\n'.join(map(json.dumps,rows)))
            self.assertEqual(archive.evidence.replay(f,data)['actual_calls'],40)
            with f.open('a') as stream:stream.write('\n'+json.dumps(rows[-1]))
            with self.assertRaises(ValueError):archive.evidence.replay(f,data)

if __name__=='__main__':unittest.main()
