import unittest
import apprentice as g,apprentice_bench as base,consensus,teach,witness

class Apprentice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool=g.make(901,160)

    def test_audit(self):
        for row in consensus.unanimous():
            self.assertTrue(g.valid(row))
            self.assertTrue(all(g.read(op,row) for op in g.grammar(3)))
        res=consensus.train(self.pool,lambda row:len(row[0])<7,901)
        self.assertEqual(res['asked'],1)
        self.assertIsNone(res['team'])

    def test_feedback(self):
        with self.assertRaises(ValueError):consensus.train(self.pool,lambda x:'False',901)
        self.assertFalse(g.valid(([1],[True],[1],[True])))
        self.assertFalse(g.valid(([1],[2,2],[1],[2])))
        self.assertIsNone(g.decide(None,self.pool[0]))
        self.assertFalse(g.decide(None,([1],[1],[1],[1])))

    def test_known(self):
        for name in base.SCENARIOS[:-1]:
            log=[]
            def answer(x):
                log.append(x)
                return base.truth(name,x)
            res=consensus.train(self.pool,answer,901)
            self.assertLessEqual(len(log),12)
            self.assertEqual(res['asked'],len(log))
            self.assertIsNotNone(res['team'])
            for row in base.hidden(198,48):
                self.assertEqual(g.decide(res['team'],row),base.truth(name,row))

    def test_failed_assumption(self):
        ordinary=consensus.train(self.pool,lambda x:True,901)
        hidden=consensus.train(self.pool,lambda x:503 not in x[1],901)
        self.assertEqual(ordinary,hidden)
        self.assertTrue(g.decide(hidden['team'],([5],[503],[5],[503])))

    def test_views(self):
        for x in self.pool[:10]:
            for y in witness.views(x):
                self.assertEqual([g.read(k,x) for k in g.grammar(3)],[g.read(k,y) for k in g.grammar(3)])

    def test_tree(self):
        data=teach.export()
        def walk(n,depth):
            if 'q' not in n:
                self.assertLessEqual(depth,12)
                self.assertEqual(n['team'] is None,n['n']!=1)
                return n['n']
            self.assertEqual(n['n'],walk(n['passBranch'],depth+1)+walk(n['failBranch'],depth+1))
            return n['n']
        self.assertEqual(walk(data['root'],0),331)
