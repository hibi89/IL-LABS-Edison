import tempfile,unittest,json,random,copy
from pathlib import Path
from unittest.mock import patch
import arena,arena_data as data,invent,engine,desk,race,model,fresh,lab,contrast,capacity

def fake(role,batch):
    rng=random.Random(role+str(batch[0]['id']))
    return dict(role=role,ids=[x['id'] for x in batch],values=[rng.randrange(2) for x in batch],
                tokens=121,seconds=.2)

def fixture(task):
    rows=data.inputs(task,'dev' if task=='help' else 'test')
    responses=[fake(k,rows[i:i+4]) for i in range(0,len(rows),4) for k in data.ROLE[task]]
    result=arena.expand(rows,responses)
    if task=='order':
        for i,r in enumerate(result):r['group']=i//12
    return result

class ArenaTests(unittest.TestCase):
    def test_ram_before_ticket(self):
        with tempfile.TemporaryDirectory() as tmp,patch('builtins.print'):
            root=Path(tmp)
            samples=iter([100,200,1800])
            capacity.wait_for_memory(root,1500,lambda:next(samples),lambda _:None)
            with self.assertRaises(RuntimeError):
                capacity.wait_for_memory(root,1500,lambda:100,lambda _:None,2)
            def stub(p,live):
                with (p/'first.attempt').open('x') as f:f.write('start')
            with patch.object(capacity,'wait_for_memory',side_effect=[None,RuntimeError('pause')]),patch.object(race,'run',side_effect=stub):
                with self.assertRaises(RuntimeError):capacity.run(root,'paired',1500)
            self.assertFalse((root/'first.attempt').exists())
    def test_split(self):
        a,b=[data.inputs('help',s) for s in ('dev','test')]
        self.assertFalse({x['family'] for x in a}&{x['family'] for x in b})
        self.assertFalse({x['text'] for x in a}&{x['text'] for x in b})
        for rows in (a,b):
            for f in {x['family'] for x in rows}:
                self.assertEqual(sorted(x['id']%8 for x in rows if x['family']==f),list(range(8)))
    def test_label_blinding(self):
        for task in arena.SPACE:
            records=fixture(task)
            for row in records:
                self.assertFalse(set(row['fields'])&{'id','gold','family','group'})
            flipped=copy.deepcopy(records)
            for row in flipped:row['gold']=not row['gold']
            for k in arena.SPACE[task]:
                a,b=[arena.score(task,k,v,True) for v in (records,flipped)]
                self.assertEqual(a['correct']+b['correct'],len(records))
                self.assertEqual([r['raw'] for r in a['trace']],[r['raw'] for r in b['trace']])
                self.assertEqual(a['tokens'],b['tokens'])
                if task=='order':self.assertFalse(a['leaks'])
    def test_routing(self):
        def reject(k):raise AssertionError(k)
        self.assertFalse(arena.act('order','check-retry',dict(bill=1,paid=0),reject))
        self.assertTrue(arena.act('order','check-retry',dict(bill=1,paid=1,path='ABA',approval=3),reject))
        self.assertFalse(arena.act('help','specialists',{},lambda k:False if k=='open' else reject(k)))
    def test_evolution(self):
        for task in arena.SPACE:
            p=arena.select(task,fixture(task))
            for variant in ('carry','reset','even'):
                prev=arena.SPACE[task][0];method='repair'
                for h in p[variant]['history']:
                    self.assertEqual(h['parent'],prev)
                    self.assertEqual(sum(v['quota'] for v in h['paths']),12)
                    for v in h['paths']:
                        self.assertEqual(v['quota'],4 if variant=='even' else 6 if method==v['method'] else 3)
                        self.assertEqual(len(set(x['key'] for x in v['attempts'])),v['quota'])
                    if variant!='reset':prev=h['champion'];method=h['method']
    def test_circuits(self):
        for task in arena.SPACE:
            records=fixture(task)
            self.assertEqual(invent.optimize(task,records),invent.optimize(task,records,False))
            self.assertEqual(len(set(invent.candidates(task))),1179 if task=='order' else 1180)
    def test_restart(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(data,'ask',side_effect=fake) as fn,patch('builtins.print'):
            root=Path(tmp);stop=root/'STOP';stop.touch()
            with self.assertRaises(RuntimeError):data.collect(root,'help','dev',True)
            stop.unlink()
            original=data.collect(root,'help','dev',True)
            self.assertEqual(fn.call_count,32)
            self.assertEqual(data.collect(root,'help','dev',True),original)
            self.assertEqual(fn.call_count,32)
            f=root/'help-dev'/'0-open.json'
            f.unlink()
            with self.assertRaises(FileExistsError):data.collect(root,'help','dev',True)
            self.assertEqual(fn.call_count,32)
            f.write_text('{}')
            with self.assertRaises(KeyError):data.collect(root,'help','dev')
    def test_bad_inputs(self):
        with self.assertRaises(ValueError):data.inputs('help','other')
        with self.assertRaises(ValueError):data.check(dict(role='abc',ids=[]),'open',[{'id':1}])
        self.assertNotIn('</script><script>attack',desk.render(dict(txt='</script><script>attack')))
    def test_batched_cost(self):
        rows=fixture('help')
        self.assertEqual(arena.score('help','direct',rows)['calls'],8)
        self.assertEqual(arena.score('help','keywords',rows)['tokens'],0)

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);demo(root)
            a=desk.build(root);b=desk.build(root,True)
            self.assertEqual(a,b)
            saved=json.loads((a.parent/'results.json').read_bytes())
            self.assertEqual(sum(sum(g) for g in saved['signals'].values()),48)
            self.assertLessEqual(saved['contrast']['captured'],saved['contrast']['missed'])
            self.assertEqual(saved['contrast']['calls'],16)
            for task,t in saved['tasks'].items():
                for side,r in saved['race'][task].items():
                    self.assertFalse(r['changed'])
                    self.assertEqual(r['calls'],t['scores'][r['key']]['calls'])
                    self.assertEqual(r['tokens'],t['scores'][r['key']]['tokens'])
            a.write_bytes(b'bad')
            with self.assertRaises(ValueError):desk.build(root,True)
            (root/'selection.json').write_text('{}')
            with self.assertRaises(ValueError):arena.run(root)

def demo(root):
    import contextlib,io
    with patch.object(data,'ask',side_effect=fake),patch.object(model,'ask',side_effect=fake),patch.object(data,'local'),contextlib.redirect_stdout(io.StringIO()):
        data.collect(root,'help','dev',True)
        prior=root/'prior';prior.mkdir()
        f=fresh.plan(data.PIN)
        lab.publish(prior/'plan.json',lab.encode(f))
        for g in f['groups']:fresh.process(prior,f,g,True)
        arena.run(root,True)
        invent.freeze(root,True)
        race.run(root,True)
        with patch.object(contrast,'reverse',side_effect=lambda batch:fake('reverse',batch)):
            contrast.run(root,True)

if __name__=='__main__':unittest.main()
