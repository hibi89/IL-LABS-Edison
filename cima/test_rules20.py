from pathlib import Path
import random,unittest
import bounded_check,questions,question_bench,spark_rules as sr,rules_bench as bench,exposure

class Inquiry(unittest.TestCase):
    def test_labels(self):
        for row in bounded_check.enumerate_all():
            self.assertEqual(bounded_check.reference(row),bench.oracle('queue',row))

    def test_exact(self):
        for task in ('queue','order'):
            rows=bench.make(task,15,'pool',192)
            bank=sr.compile_rows(rows);mask=(1<<len(rows))-1
            gold=sum(int(bench.oracle(task,x))<<i for i,x in enumerate(rows))
            program,_=sr.synthesize(bank,mask,gold)
            bits,_=sr.execute(program,bank,mask)
            self.assertEqual([sr.predict(program,x)[0] for x in rows],[(bits>>i)&1 for i in range(len(rows))])
            known=(1<<30)-1
            self.assertEqual(sr.synthesize(bank,known,gold),sr.synthesize(bank,known,gold^(mask^known)))

    def test_changes(self):
        original=bench.make('queue',55,'pool',192)
        for x in original[:12]:
            for y in questions.alternatives(x,5):
                self.assertEqual(x[0],y[0])
                self.assertEqual(sum(a!=b for a,b in zip(x,y)),1)
                self.assertTrue(all(len(field)>0 for field in y))
        calls=[]
        def judge(x):
            calls.append(x)
            return bench.oracle('queue',x)
        steps=questions.induce(original,judge,55,'contrast')
        self.assertEqual(len(calls),52)
        self.assertEqual([s['n'] for s in steps],[28,36,44,52])

    def test_control(self):
        bad=dict(default=True,steps=[])
        rows=bench.make('queue',310,'shift',80)
        self.assertGreater(sum(sr.predict(bad,x)[0]!=bounded_check.reference(x) for x in rows),0)
        for t in ('order','queue'):
            got=exposure.run(t,41,['random','active'])
            reference=bench.run_seed(t,41)
            for k in ('random','active'):
                self.assertEqual([x['program'] for x in got['programs'][k]],[x['program'] for x in reference[k]])

if __name__=='__main__':unittest.main()
