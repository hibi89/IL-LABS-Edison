from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
import dialect as d,observatory as obs

class Formats(unittest.TestCase):
    def test_strict(self):
        for s in ('[true,1,0,1]','[1,0,0,1,1]','[1,0,1,2]','[1,1.0,1,1]','[0,1]'):
            with self.assertRaises(ValueError):d.parse('latest/digits/array',s)
        with self.assertRaises(ValueError):
            d.parse('original/digits/named','{"A":1,"B":1,"C":1,"D":1,"D":0}')
        self.assertEqual(d.parse('latest/words/named','{"D":"긴급","C":"일반","B":"일반","A":"긴급"}'),[1,0,0,1])
        self.assertEqual(d.parse('audit/letters/free','A, B, B, A\n'),[1,0,0,1])
        with self.assertRaises(ValueError):d.parse('audit/digits/free','1,0,0,1 because')
    def test_order(self):
        rows=obs.training()[:8]
        raw=[]
        for k,r,batch in d.script(rows,['audit/letters/free'],3):
            raw.append(dict(reverse=r,ids=[x['uid'] for x in batch],values=[x['gold'] for x in batch],tokens=10,seconds=2))
        grade=d.grade(rows,raw)
        self.assertEqual((grade['correct'],grade['flips'],grade['calls'],grade['tokens']),(8,0,2,20))
        raw[0]['values']=[None]*4
        grade=d.grade(rows,raw)
        self.assertEqual(grade['invalid']+grade['reverse_invalid'],4)
        self.assertEqual(grade['loss'],20)
        with self.assertRaises(ValueError):d.grade(rows,raw[1:])
    def test_freeze(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(obs,'ensure_local'),patch.object(obs,'ready',return_value=2500),patch.object(d,'observe',return_value=dict(values=[0]*4,tokens=40,seconds=2)) as fn:
            root=Path(tmp);rows=obs.training()[:8]
            args=(root,'fit0',rows,['original/words/array'],'seal')
            data=d.block(*args,True)
            self.assertEqual(d.block(*args),data)
            self.assertEqual(fn.call_count,4)
            with self.assertRaises(ValueError):d.block(*args[:-1],'changed')

if __name__=='__main__':unittest.main()
