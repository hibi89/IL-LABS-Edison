import unittest
import observatory as obs,sparks,weave,forge

class Reader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=obs.training()
        cls.answers={x['uid']:{'direct':{'value':int(i%3==0)}} for i,x in enumerate(cls.data)}

    def test_bank(self):
        atoms=sparks.mine(self.data)
        for policy in weave.POLICIES:
            kept=sparks.choose(atoms,policy)
            self.assertEqual(len(kept),{'empty':0,'all':42}.get(policy,18))
            self.assertEqual(len(set(sparks.key(a) for a in kept)),len(kept))
        self.assertEqual(sparks.vector({'positive':'완료됨','negative':'완료됨'}),{})

    def test_crossfit(self):
        rows=self.data[:32]
        changes=[dict(x,gold=1-x['gold']) if x['family']=='d0-1' else x for x in rows]
        a,b=[sparks.training(z,'bridge') for z in (rows,changes)]
        self.assertTrue(all(a[x['uid']]==b[x['uid']] for x in rows if x['family']=='d0-1'))

    def test_rule(self):
        program=weave.train(self.data,self.answers)
        self.assertEqual(program['stream'][0]['rule'],('direct',)*3)
        self.assertEqual(len(program['stream']),4)
        self.assertTrue(all(len(r['held']['wrong'])==r['held']['fn']+r['held']['fp'] for r in program['stream']))
        for policy in weave.POLICIES:
            a=program['readers'][policy]
            self.assertLessEqual(a['tried'],576)
            self.assertTrue(all(sparks.predict(a,r['text']) in (0,1) for r in self.data))

    def test_cost(self):
        first=dict(uid='1',gold=0,direct=0,all=1)
        second=dict(uid='2',gold=1,direct=1,all=0)
        result=weave.assess(('all','direct','all'),[first,second])
        self.assertEqual(result['needs'],['1'])
        self.assertEqual(result['broken'],['2'])

if __name__=='__main__':unittest.main()
