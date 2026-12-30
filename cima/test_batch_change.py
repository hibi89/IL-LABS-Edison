import unittest,copy
import batch_change as f,collision,collision_bench,certificate,spark_rules

class TestBatch(unittest.TestCase):
    def test_repeat(self):
        a=[1,2,3];b=[1,4,5]
        for c,d,after,want in [([2,3],[4,5],b,True),([2,3],[4,4],[1,4,4],False),
             ([2,3,3],[4,5,5],b,False),([2,3],[4,5],[1,5,5],False),([1],[1],a,False)]:
            self.assertEqual(f.oracle((a,after,c,d)),want)
            self.assertEqual(f.independent((a,after,c,d)),want)

    def test_mutations(self):
        x=([1,2,3],[1,4,5],[2,3],[4,5]);backup=copy.deepcopy(x)
        rows=list(collision.linked(x))
        self.assertEqual(x,backup)
        self.assertTrue(all(r[0]==x[0] for r in rows))
        self.assertIn(([1,2,3],[1,4,4],[2,3],[4,4]),rows)

    def test_budget(self):
        log=[]
        def feedback(x):
            log.append(x)
            return f.oracle(x)
        frozen=collision.learn(f.sample(501,'pool',192),feedback,501)
        self.assertEqual(len(log),52)
        self.assertEqual([s['n'] for s in frozen],[28,36,44,52])
        p=frozen[-1]['program']
        self.assertIsNotNone(certificate.certify(p))
        for row in collision_bench.hard(71,96):
            self.assertEqual(spark_rules.predict(p,row)[0],f.independent(row))

    def test_refuse(self):
        steps=[[s,False,False] for s in sorted(certificate.REQUIRED)]
        steps.append(['len(A)<len(B)',False,True])
        p=dict(steps=steps,default=False)
        self.assertEqual(certificate.certify(p),'at-most')
        p['steps'][-1][1]=True
        self.assertIsNone(certificate.certify(p))
        p['steps'][-1]=['ends(D)',False,True]
        self.assertIsNone(certificate.certify(p))
        p['steps'].pop()
        self.assertIsNone(certificate.certify(p))
