"""Local observations for CIMA 2.0. A role sees text, never the fixture key."""
import json,time,math,sys,random,argparse
from pathlib import Path
import arena_data,contrast,patient,capacity,model,engine,lab
PIN=arena_data.PIN
PROMPTS={
    'direct':arena_data.QUESTIONS['triage'],
    'permuted':arena_data.QUESTIONS['triage'],
    'final':'각 문의를 읽고 마지막 상태로 구분해. 이미 해결됐거나 취소한 요청은 0, 아직 해결 전이지만 계속 작업 가능하고 오늘이 기한이 아니면 1, 미해결이고 업무가 막혔거나 오늘 안에 필요하면 2. 각 문의마다 0, 1, 2 중 하나를 선택해.',
    'exception':'이미 정상화되었거나, 미해결이어도 업무를 계속할 수 있고 당일 마감이 아니라면 일반 1. 그 밖의 긴급한 경우는 0. 가장 최근 상태로 판단해.',
    'single':'고객 문의 한 건이다. 이미 해결된 경우 0. 아직 문제라면 업무 진행 불가 또는 오늘 안에 필요 중 하나만 충족해도 1, 나머지는 0. 숫자 한 개의 배열만 출력해.'}
ROLES=tuple(PROMPTS)
def training():
    groups=[arena_data.inputs('help','dev'),arena_data.inputs('help','test'),contrast.cases()]
    return [dict(uid=f'd{g}-{x["id"]}',family=f'd{g}-{x["id"]//8}',text=x['text'],
                 gold=int(bool(x['id']&4 and x['id']&3))) for g,xs in enumerate(groups) for x in xs]

def schedule(records,roles):
    if not records or len(records)%4 or len({r['uid'] for r in records})!=len(records):raise ValueError('inputs')
    if len(set(roles))!=len(roles) or not set(roles)<=set(ROLES):raise ValueError('roles')
    rng=random.Random(77120)
    for i in range(0,len(records),4):
        group=records[i:i+4];order=list(roles);rng.shuffle(order)
        for k in order:
            if k=='single':
                for row in group:yield k,[row]
            else:yield k,group[::-1] if k=='permuted' else group

def prompt(role,texts):
    if role in ('direct','permuted'):
        return PROMPTS[role]+' 각 행의 마지막 상태를 반영해. 그 외는 0. 네 행 순서대로 숫자 배열만 출력.\n'+'\n'.join(texts)
    if role=='single':return PROMPTS[role]+'\n'+texts[0]
    return PROMPTS[role]+' 네 행을 독립적으로 보고 순서대로 숫자 배열만 출력.\n'+'\n'.join(texts)

def ask(role,texts):
    n=len(texts);choices=[0,1,2] if role=='final' else [0,1]
    start=time.monotonic()
    out=patient.request('generate',dict(model=model.NAME,prompt=prompt(role,texts),stream=False,
        format={'type':'array','minItems':n,'maxItems':n,'items':{'type':'integer','enum':choices}},
        options=dict(num_ctx=2048,num_thread=3,num_predict=40,temperature=0,seed=17)))
    return dict(seconds=round(time.monotonic()-start,3),tokens=out['prompt_eval_count']+out['eval_count'],
                values=json.loads(out['response']))

def ready(root,deadline,cold=False):
    # Soft admission threshold, never kills a process or changes OS settings.
    while True:
        if (root/'STOP').exists() or time.time()>=deadline:raise RuntimeError('checkpoint stop')
        free=capacity.available() if sys.platform=='win32' else None
        if free is None or free>=(3900 if cold else 1536):return free
        time.sleep(5)

def ensure_local(root,deadline):
    tags=patient.request('tags')['models']
    if not any(m['name']==model.NAME and m['digest']==PIN and not m.get('remote_host') and not m.get('remote_model') for m in tags):
        raise RuntimeError('no pinned local model')
    active=model.request('ps')['models']
    ready(root,deadline,not any(m['digest']==PIN for m in active))

def validate(r,k,ids):
    if r['ids']!=ids or r['role']!=k or len(r['values'])!=len(ids):raise ValueError('role mismatch')
    if any(type(i)!=int or i not in ((0,1,2) if k=='final' else (0,1)) for i in r['values']):raise ValueError('response')
    if type(r['tokens'])!=int or not 0<r['tokens']<=2048 or not 0<=r['seconds']<math.inf:raise ValueError('cost')

def collect(root,name,records,roles=ROLES,live=False,deadline=0,seal='development'):
    jobs=list(schedule(records,roles));folder=root/name
    if live:folder.mkdir(parents=True,exist_ok=True)
    header=dict(inputs=engine.digest(records),roles=list(roles),code=engine.digest([
        Path(m.__file__).read_text(encoding='utf8') for m in (sys.modules[__name__],patient)]),
        model=PIN,seal=seal,requests=len(jobs),token_cap=512*len(jobs)+2048)
    lab.publish(folder/'study.json',lab.encode(header),not live)
    total=0;out=[];active=False
    for i,(k,batch) in enumerate(jobs):
        ids=[x['uid'] for x in batch]
        f=folder/f'{i:04d}.json'
        if live and not f.exists():
            if not active or i%12==0:
                ensure_local(root,deadline);active=True
            if total+2048>header['token_cap']:raise RuntimeError('token cap')
            for attempt in range(2):
                ticket=folder/f'{i:04d}-{attempt}.attempt'
                failure=ticket.with_suffix('.failed')
                if failure.exists():continue
                free=ready(root,deadline)
                with ticket.open('x') as w:w.write(str(int(time.time())))
                began=time.monotonic()
                try:
                    result=dict(ask(k,[x['text'] for x in batch]),ids=ids,role=k,free=free)
                    validate(result,k,ids)
                except (TimeoutError,OSError,ValueError,KeyError) as exc:
                    lab.publish(failure,lab.encode(dict(error=type(exc).__name__,seconds=round(time.monotonic()-began,3))))
                    print('failure',name,i,k,type(exc).__name__,flush=True)
                    if attempt==0:time.sleep(4);ensure_local(root,deadline)
                    continue
                lab.publish(f,lab.encode(result))
                if i%8==0 or i+1==len(jobs):print(name,i+1,len(jobs),k,result['seconds'],free,flush=True)
                break
        row=json.loads(f.read_bytes())
        validate(row,k,ids)
        total+=row['tokens'];out.append(row)
    if total>header['token_cap']:raise ValueError('cap')
    receipt=dict(plan=engine.digest(header),responses=engine.digest(out),tokens=total)
    lab.publish(folder/'receipt.json',lab.encode(receipt),not live)
    return out

def unpack(records,responses):
    answer={r['uid']:{} for r in records}
    for index,row in enumerate(responses):
        k=row['role']
        for uid,v in zip(row['ids'],row['values'],strict=True):
            if k in answer[uid]:raise ValueError('duplicate')
            answer[uid][k]=dict(value=int(v==2 if k=='final' else not v if k=='exception' else v),
                raw=v,call=index,tokens=row['tokens'],seconds=row['seconds'])
    return answer

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path);p.add_argument('--until',type=int,default=0)
    args=p.parse_args()
    collect(args.root,'dev',training(),live=bool(args.until),deadline=args.until)
