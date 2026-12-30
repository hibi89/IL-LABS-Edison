"""Study C: evolve prompt and response formats from measured slot bias.
All inputs are local synthetic four-case batches. Outputs are untrusted labels only.
"""
import argparse,json,math,time,random,re
from collections import Counter
from pathlib import Path
import engine,observatory as obs,patient,model,lab,challenges,lab20

TOKENS={'digits':('0','1'),'letters':('B','A'),'words':('일반','긴급')}
HEADS={
 'original':obs.PROMPTS['direct']+' 각 행의 마지막 상태를 반영해.',
 'latest':'고객 문의를 마지막 상황 기준으로 읽어. 해결 또는 철회됐으면 일반. 미해결이라면 업무가 전부 중단되거나 오늘 마감일 때만 긴급이고 나머지는 일반.',
 'audit':'한 건씩 독립 판정한다. 문제가 끝났으면 일반. 아직 남았으면 업무 불가능 또는 오늘 기한 중 하나라도 참일 때 긴급, 아니면 일반. 답의 개수나 분포는 정해지지 않았다.'}
KEYS='ABCD'
SPLITS=lab20.SPLITS

def propose(dev,raw):
    """A measured position collapse triggers alternate label and shape families."""
    original=[r for r in raw if r['role']=='direct']
    by_id={x['uid']:x['gold'] for x in dev}
    rates=[[sum(by_id[r['ids'][j]] for r in original),sum(r['values'][j] for r in original)] for j in range(4)]
    collapse=any(0<a<len(original) and b in (0,len(original)) for a,b in rates)
    choices=['original/digits/named','original/words/array','latest/digits/array','latest/words/named']
    if collapse:choices+=['audit/letters/free','latest/letters/array','audit/words/array','audit/digits/free']
    return rates,choices

def construct(code,texts):
    head,codec,shape=code.split('/')
    lo,hi=TOKENS[codec]
    if len(texts)!=4:raise ValueError('batch')
    schema={'type':'string','enum':[lo,hi]} if codec!='digits' else {'type':'integer','enum':[0,1]}
    body=dict(model=model.NAME,stream=False,options=dict(num_ctx=2048,num_thread=3,num_predict=40,temperature=0,seed=17))
    rule=HEADS[head]+f' 일반은 {lo}, 긴급은 {hi}.'
    if shape=='array':
        body['format']={'type':'array','minItems':4,'maxItems':4,'items':schema}
        body['prompt']=rule+' 네 행 순서대로 값 4개의 배열만 출력.\n'+'\n'.join(texts)
    elif shape=='named':
        body['format']={'type':'object','properties':{k:schema for k in KEYS},'required':list(KEYS),'additionalProperties':False}
        body['prompt']=rule+' A, B, C, D의 답을 JSON 객체로 출력.\n'+'\n'.join(f'{k}. {s}' for k,s in zip(KEYS,texts))
    elif shape=='free':
        body['prompt']=rule+' 네 줄 순서대로 답 4개를 쉼표로 구분해 한 줄로 출력. 설명 없이 답만 써.\n'+'\n'.join(texts)
    else:raise ValueError('shape')
    return body

def parse(code,response):
    _,codec,shape=code.split('/')
    labels=TOKENS[codec]
    if shape=='free':
        values=[v.strip() for v in response.strip().split(',')]
    else:
        def unique(items):
            if len({k for k,v in items})!=len(items):raise ValueError('duplicate key')
            return dict(items)
        values=json.loads(response,object_pairs_hook=unique)
        if shape=='named':
            if type(values)!=dict or set(values)!=set(KEYS):raise ValueError('fields')
            values=[values[k] for k in KEYS]
        if type(values)!=list or any(type(v)!=(int if codec=='digits' else str) for v in values):
            raise ValueError('type')
    if len(values)!=4 or any(str(v) not in labels for v in values):raise ValueError('labels')
    return [int(str(v)==labels[1]) for v in values]

def observe(code,batch):
    body=construct(code,[x['text'] for x in batch])
    t=time.monotonic()
    r=patient.request('generate',body)
    elapsed=round(time.monotonic()-t,3)
    try:values=parse(code,r['response'])
    except (ValueError,TypeError):values=[None]*4
    return dict(seconds=elapsed,tokens=r['prompt_eval_count']+r['eval_count'],values=values)

def script(records,codes,seed):
    rng=random.Random(seed)
    for i in range(0,len(records),4):
        seq=list(codes);rng.shuffle(seq)
        for k in seq:
            for reverse in ([False,True] if rng.random()<.5 else [True,False]):
                rows=records[i:i+4]
                yield k,reverse,rows[::-1] if reverse else rows

def block(root,tag,rows,codes,seal,live=False,deadline=0):
    folder=root/'dialect'/tag
    if live:folder.mkdir(parents=True,exist_ok=True)
    plan=dict(seal=seal,rows=engine.digest(rows),codes=codes,model=obs.PIN,
        module=engine.digest(Path(__file__).read_text(encoding='utf8')),
        calls=len(codes)*len(rows)//2,cap=len(codes)*len(rows)*256+2048)
    lab.publish(folder/'plan.json',lab.encode(plan),not live)
    data={c:[] for c in codes};total=0;started=False
    for i,(code,reverse,batch) in enumerate(script(rows,codes,tag)):
        f=folder/f'{i:04d}.json'
        meta=dict(code=code,reverse=reverse,ids=[r['uid'] for r in batch])
        if live and not f.exists():
            if not started or i%12==0:obs.ensure_local(root,deadline);started=True
            if total+2048>plan['cap']:raise RuntimeError('limit')
            for trial in range(2):
                marker=folder/f'{i:04d}-{trial}.attempt'
                failure=marker.with_suffix('.failed')
                if failure.exists():continue
                free=obs.ready(root,deadline)
                with marker.open('x') as w:w.write(str(int(time.time())))
                t=time.monotonic()
                try:r=dict(observe(code,batch),**meta,free=free)
                except (OSError,ValueError,KeyError) as exc:
                    lab.publish(failure,lab.encode(dict(error=type(exc).__name__,seconds=round(time.monotonic()-t,3))))
                    if not trial:time.sleep(5);obs.ensure_local(root,deadline)
                    continue
                lab.publish(f,lab.encode(r))
                if i%8==0 or i+1==plan['calls']:print(tag,i+1,plan['calls'],code,r['seconds'],flush=True)
                break
        r=json.loads(f.read_bytes())
        if any(r[k]!=v for k,v in meta.items()):raise ValueError('context')
        if type(r['tokens'])!=int or not 0<r['tokens']<=2048 or not 0<=r['seconds']<math.inf:raise ValueError('cost')
        if len(r['values'])!=4 or (r['values']!=[None]*4 and not all(type(v)==int and v in (0,1) for v in r['values'])):raise ValueError('values')
        total+=r['tokens'];data[code].append(r)
    lab.publish(folder/'receipt.json',lab.encode(dict(plan=engine.digest(plan),data=engine.digest(data),cost=total)),not live)
    return data

def grade(rows,responses):
    traces=[];gold={x['uid']:x['gold'] for x in rows}
    forward={};reverse={}
    for r in responses:
        group=reverse if r['reverse'] else forward
        for uid,v in zip(r['ids'],r['values'],strict=True):
            if uid in group:raise ValueError('repeated response')
            group[uid]=v
    if set(forward)!=set(gold) or set(reverse)!=set(gold):raise ValueError('missing response')
    for uid,g in gold.items():traces.append(dict(uid=uid,gold=g,raw=forward[uid],reversed=reverse[uid]))
    f=[x for x in responses if not x['reverse']]
    def mistakes(field):
        fp=sum(t[field]==1 and not t['gold'] for t in traces)
        fn=sum(t[field]==0 and t['gold'] for t in traces)
        invalid=sum(t[field] is None for t in traces)
        return fp,fn,invalid
    fp,fn,bad=mistakes('raw');rp,rn,rb=mistakes('reversed')
    flips=sum(x['raw']!=x['reversed'] for x in traces)
    return dict(n=len(rows),correct=len(rows)-fp-fn-bad,fp=fp,fn=fn,invalid=bad,flips=flips,
        reverse_invalid=rb,reverse_fp=rp,reverse_fn=rn,reverse_correct=len(rows)-rp-rn-rb,
        tokens=sum(x['tokens'] for x in f),calls=len(f),seconds=round(sum(x['seconds'] for x in f),3),
        paired_tokens=sum(x['tokens'] for x in responses),loss=fp+rp+3*(fn+rn)+4*(bad+rb)+flips,trace=traces)

def rank(s):
    return (s['invalid']+s['reverse_invalid'],s['loss'],s['fn']+s['reverse_fn'],s['paired_tokens'])

def control(rows,raw):
    selected=[dict(x,reverse=x['role']=='permuted') for x in raw if x['role'] in ('direct','permuted')]
    return grade(rows,selected)

def train(root,live=False,deadline=0):
    dev=obs.training();raw=obs.collect(root,'dev',dev)
    rates,codes=propose(dev,raw)
    # First four families, next six, final four. Entire prompt variants advance.
    parent=engine.digest(dict(rates=rates,raw=engine.digest(raw)))
    stages=[]
    for j,(a,b,keep) in enumerate([(0,32,4),(32,80,2),(80,112,1)]):
        rows=dev[a:b]
        data=block(root,'fit'+str(j),rows,codes,parent,live,deadline)
        scores={k:grade(rows,data[k]) for k in codes}
        codes=sorted(scores,key=lambda k:(rank(scores[k]),k))[:keep]
        stage=dict(scores=scores,selected=codes)
        stages.append(stage);parent=engine.digest(stage)
    plan=dict(stages=stages,winner=codes[0],rates=rates,
              baseline=control(dev,raw),target='both: pass direct accuracy+no FP/FN regression, zero invalid, flips<=10%, tokens<=1.5x')
    lab.publish(root/'dialect'/'chosen.json',lab.encode(plan),not live)
    return plan

def run(root,live=False,deadline=0):
    plan=train(root,live,deadline)
    lock=json.loads((root/'lock.json').read_bytes())
    out={}
    for s in lab20.SPLITS:
        rows=challenges.support(s)
        original=obs.collect(root,s,rows,seal=engine.digest(lock))
        a=control(rows,original)
        code=plan['winner']
        trial=block(root,s,rows,[code],engine.digest(plan),live,deadline)
        b=grade(rows,trial[code])
        passed=b['correct']>a['correct'] and b['fp']<=a['fp'] and b['fn']<=a['fn'] and not (b['invalid']+b['reverse_invalid']) and b['flips']*10<=len(rows) and b['tokens']*2<=3*a['tokens']
        out[s]=dict(direct=a,selected=b,eligible=passed)
    lab.publish(root/'dialect'/'results.json',lab.encode(out),not live)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--until',type=int,default=0)
    p.add_argument('--train',action='store_true')
    args=p.parse_args()
    if args.train:print(train(args.root,bool(args.until),args.until)['winner'])
    else:
        for s,v in run(args.root,bool(args.until),args.until).items():
            print(s,[(k,v['selected'][k]) for k in ('correct','fp','fn','flips','invalid','tokens')],v['eligible'])
