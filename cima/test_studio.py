import unittest,random,tempfile,json
from pathlib import Path
import studio,tournament,portable,transfer20,observatory,memory20

class Teams(unittest.TestCase):
    def setUp(self):
        self.base,self.blocks=tournament.course()
    def test_separation(self):
        future=transfer20.rows('grid')+transfer20.rows('dialog')
        self.assertEqual(len(future),96)
        studio.valid_rows(self.base+sum(self.blocks,[])+future)
        self.assertFalse(set(r['family'] for r in future)&set(r['family'] for r in self.base+sum(self.blocks,[])))
        self.assertEqual(len(list(studio.formulas())),1596)
    def test_search(self):
        rows=self.base[:64]
        rng=random.Random(31)
        votes={k:[rng.randrange(2) for _ in rows] for k in studio.READERS}
        choice,_=studio.search(rows,votes)
        def grade(form):
            s=studio.judge(form,votes,rows)
            return s['loss']+studio.complexity(form)-1
        self.assertEqual(grade(choice['weighted']),min(grade(f) for f in studio.formulas()))
    def test_roles(self):
        rows=self.base[:32]
        inputs=[row['text'] for row in self.blocks[0]]
        for name in studio.READERS:
            raw=portable.export_reader(name,rows)
            rule=studio.fit(rows,*name.split('.'))
            if raw['method']=='nearest':continue
            for x in inputs:
                self.assertAlmostEqual(studio.dot(studio.vector(x,raw['view']),raw['weights'])+raw['bias'],rule(x),12)
    def test_unseen_inputs(self):
        rows=self.base[:48]
        bank=studio.remember(rows,'full')
        v=studio.signals(bank,[x['text'] for x in self.blocks[0]])
        self.assertTrue(all(len(r)==24 for r in v.values()))
        self.assertEqual(set(v),set(studio.READERS))
    def test_memory_budget(self):
        for policy in studio.MEMORIES:
            bank=studio.remember(self.base,policy)
            self.assertEqual(len(bank),112 if policy=='full' else 64)
            self.assertEqual(len(set(x['uid'] for x in bank)),len(bank))
    def test_invalid(self):
        with self.assertRaises(ValueError):studio.valid_rows(self.base+self.base)
        with self.assertRaises(ValueError):studio.apprenticeship(self.base,[self.base[:4]])
        with self.assertRaises(ValueError):studio.remember(self.base,'whatever')
        with self.assertRaises(ValueError):studio.infer(dict(training='other'),self.base,['text'])

if __name__=='__main__':unittest.main()
