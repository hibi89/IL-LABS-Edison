from pathlib import Path
import io,contextlib,json,random,tempfile,time,unittest
from unittest.mock import patch
import challenges,engine,forge,memory20 as memory,observatory as obs,lab20

def proxy(k,texts):
    # Deterministic test double only. No label or input ID reaches this function.
    rng=random.Random(k+str(texts))
    return dict(values=[rng.randrange(3 if k=='final' else 2) for x in texts],seconds=1,tokens=100)

def simulate(root):
    with contextlib.redirect_stdout(io.StringIO()),patch.object(obs,'ready',return_value=9999),\
         patch.object(obs,'ensure_local'),patch.object(obs,'ask',side_effect=proxy):
        obs.collect(root,'dev',obs.training(),live=True)
        return lab20.run(root,True)

class Study(unittest.TestCase):
    def test_partitions(self):
        train=obs.training()
        fresh=[x for k in lab20.SPLITS for x in challenges.support(k)]
        self.assertEqual(len(set(r['text'] for r in train+fresh)),224)
        self.assertEqual(len(set(r['uid'] for r in train+fresh)),224)
        self.assertEqual(len(set(r['family'] for r in train+fresh)),28)
        self.assertEqual(sum(r['gold'] for r in fresh),48)
        self.assertEqual(len(list(obs.schedule(train,obs.ROLES))),224)
        for k,batch in obs.schedule(train,obs.ROLES):
            prompt=obs.prompt(k,[x['text'] for x in batch])
            for r in batch:self.assertNotIn(r['uid'],prompt)

    def test_contrasts(self):
        rows=obs.training()
        atoms=memory.mine(rows)
        self.assertEqual(len(atoms),42)
        self.assertEqual(sum(a['axis']=='state' for a in atoms),14)
        self.assertTrue(all(a['pairs']==4 for a in atoms))
        self.assertEqual(len(memory.keep(atoms)),18)
        self.assertEqual(len(memory.keep(atoms,'off')),0)
        self.assertEqual(memory.keep(atoms,'recent',0),[])
        self.assertEqual(memory.mine(rows),memory.mine(list(reversed(rows))))
        self.assertEqual(memory.mine([dict(x,gold=0) for x in rows]),[])
        train=rows[:32]
        flipped=[dict(x,gold=1-x['gold']) if x['family']=='d0-0' else x for x in train]
        a,b=memory.grouped(train),memory.grouped(flipped)
        for r in train:
            if r['family']=='d0-0':self.assertEqual(a[r['uid']],b[r['uid']])

    def test_roles_and_cost(self):
        records=obs.training()
        rules=list(obs.schedule(records,obs.ROLES))
        raw=[dict(proxy(k,[x['text'] for x in b]),role=k,ids=[x['uid'] for x in b]) for k,b in rules]
        answers=obs.unpack(records,raw)
        x=forge.build_features(records,answers,'off',[])
        self.assertEqual(forge.evaluate('direct',x)['calls'],28)
        self.assertEqual(forge.evaluate('single',x)['calls'],112)
        self.assertEqual(forge.evaluate('keywords',x)['calls'],0)
        expr=('keywords','exception','direct')
        r=forge.evaluate(expr,x,True)
        self.assertTrue(all(len(t['inspected'])==2 for t in r['trace']))
        v=forge.evaluate(expr,[dict(t,gold=1-t['gold']) for t in x],True)
        self.assertEqual(r['correct']+v['correct'],112)
        self.assertEqual([t['raw'] for t in r['trace']],[t['raw'] for t in v['trace']])
        with self.assertRaises(ValueError):obs.unpack(records,raw+raw)
        with self.assertRaises(ValueError):obs.validate(dict(raw[0],tokens=0),raw[0]['role'],raw[0]['ids'])

    def test_prequential(self):
        data=obs.training()
        raw=[dict(proxy(k,[x['text'] for x in b]),role=k,ids=[x['uid'] for x in b]) for k,b in obs.schedule(data,obs.ROLES)]
        answers=obs.unpack(data,raw)
        parts=forge.prepare(data,answers,'select')
        for train,valid in parts:
            self.assertFalse({x['family'] for x in train}&{x['family'] for x in valid})
        plan=forge.evolve(parts)
        for i,r in enumerate(plan['rounds']):
            self.assertEqual(sum(len(p['trials']) for p in r['proposals']),24)
            if i:self.assertEqual(r['parent'],plan['rounds'][i-1]['selected'])
            for p in r['proposals']:
                for t in p['trials']:self.assertLessEqual(forge.depth(t['expr']),3)

    def test_interruption(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(obs,'ensure_local'),patch.object(obs,'ready',return_value=10000),\
              patch.object(obs,'ask',side_effect=proxy) as fn,contextlib.redirect_stdout(io.StringIO()):
            root=Path(tmp);r=obs.training()[:4]
            obs.collect(root,'check',r,live=True)
            self.assertEqual(fn.call_count,8)
            obs.collect(root,'check',r,live=True)
            self.assertEqual(fn.call_count,8)
            (root/'check/0002.json').unlink()
            with self.assertRaises(FileExistsError):obs.collect(root,'check',r,live=True)
            self.assertEqual(fn.call_count,8)

    def test_freeze(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);first=simulate(root)
            second=lab20.run(root)
            self.assertEqual(engine.digest(first),engine.digest(second))
            f=root/'matrix/0000.json'
            row=json.loads(f.read_bytes());row['tokens']+=1;f.write_text(json.dumps(row))
            with self.assertRaises(ValueError):lab20.run(root)

if __name__=='__main__':unittest.main()
