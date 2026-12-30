"""Separate follow-up on novel synthetic phrases, original and reverse prompts."""
from pathlib import Path
import sys,json,random,time
import arena_data as pool,model,engine,lab
NEG='해결됐거나, 아직 미해결이어도 작업이 가능하고 오늘까지 처리할 필요가 없으면 일반 문의 1. 미해결이고 업무가 막혔거나 금일 마감이면 긴급 문의 0.'
def cases():
    kinds=[
        ('새 문서를 한 장도 못 만들어요','서식은 깨져도 문서 작성은 됩니다','오늘 중 꼭 제출해야 합니다','제출은 사흘 뒤라 여유 있습니다','이제 제대로 돼서 요청 취소합니다','여전히 불편해서 문의 남겨요'),
        ('첨부가 전혀 안 돼서 일을 이어갈 수 없어요','파일을 나누면 계속 올릴 수 있어요','내일 아침까지 기다릴 수 없습니다. 오늘이 마감이에요','급하지 않으니 다음 주에 보셔도 돼요','추가로 만지니 문제 사라졌습니다','답변을 기다리고 있습니다'),
        ('배차가 한 대도 안 잡혀 운송이 중단됐어요','수기 배차로 일단 돌리고 있어요','오늘 운행 끝나기 전에 부탁해요','며칠 지나도 상관없어요','방금 기사님이 조치해서 끝났어요','아직 조치 전이에요'),
        ('정산 단계에서 막혀서 더는 진행이 안 됩니다','화면이 느려도 정산은 가능해요','금일이 지나면 기한을 넘겨요','처리 날짜는 다음 달입니다','좀 전에 해결했으니 이 건은 닫아 주세요','문제가 계속되고 있어요')]
    result=[]
    for f,(stop,ok,now,later,done,pending) in enumerate(kinds):
        for i in range(8):
            fields=[stop if i&1 else ok,now if i&2 else later]
            if f%2:fields.reverse()
            fields.append(pending if i&4 else done)
            result.append(dict(id=len(result),text='. '.join(fields)+'.'))
    random.Random(41073).shuffle(result)
    return result

def reverse(batch):
    # Keep model options and batch format identical to the primary question.
    prompt=NEG+' 각 행의 마지막 상태를 반영해. 그 외는 0. 네 행 순서대로 숫자 배열만 출력.\n'
    prompt+='\n'.join(x['text'] for x in batch)
    start=time.monotonic()
    out=model.request('generate',dict(model=model.NAME,prompt=prompt,stream=False,
        format={'type':'array','minItems':4,'maxItems':4,'items':{'type':'integer','enum':[0,1]}},
        options=dict(num_ctx=2048,num_thread=3,num_predict=40,temperature=0,seed=17)))
    return dict(role='reverse',ids=[x['id'] for x in batch],values=json.loads(out['response']),
        tokens=out['prompt_eval_count']+out['eval_count'],seconds=round(time.monotonic()-start,3))

def run(root,live=False):
    d=root/'contrast'
    if live:d.mkdir(parents=True,exist_ok=True)
    data=cases()
    p=dict(model=pool.PIN,inputs=engine.digest(data),primary=pool.QUESTIONS['triage'],secondary=NEG,
        source=engine.digest([Path(m.__file__).read_text(encoding='utf8') for m in (sys.modules[__name__],model,pool)]),
        cap=[16,12288],review='original negative and reverse zero',criterion='fewer misses, review <= 8 of 32')
    lab.publish(d/'plan.json',lab.encode(p),not live)
    if live:pool.local()
    trace=[];calls=[]
    for j in range(0,32,4):
        batch=data[j:j+4];votes={}
        for role in (['triage','reverse'] if j%8==0 else ['reverse','triage']):
            file=d/f'{j}-{role}.json'
            if sum(r['tokens'] for r in calls)+2048>p['cap'][1]:raise RuntimeError('cap')
            if live and not file.exists():
                if (root/'STOP').exists():raise RuntimeError('pause')
                with file.with_suffix('.attempt').open('x') as f:f.write('started')
                r=pool.ask(role,batch) if role=='triage' else reverse(batch)
                pool.check(r,role,batch)
                lab.publish(file,lab.encode(r))
                print(j,role,flush=True)
            r=json.loads(file.read_bytes());pool.check(r,role,batch)
            votes[role]=r['values'];calls.append(r)
        for i,x in enumerate(batch):
            gold=bool(x['id']&4 and x['id']&3)
            direct=bool(votes['triage'][i]);inverse=not votes['reverse'][i]
            trace.append(dict(**x,gold=gold,direct=direct,inverse=inverse,review=not direct and inverse))
    missed=sum(x['gold'] and not x['direct'] for x in trace)
    queue=[x for x in trace if x['review']]
    captured=sum(x['gold'] for x in queue)
    return dict(n=len(trace),missed=missed,review=len(queue),captured=captured,
                fp=sum(x['direct'] and not x['gold'] for x in trace),trace=trace,
                eligible=captured>0 and len(queue)<=8,calls=len(calls),
                tokens=sum(r['tokens'] for r in calls),seconds=round(sum(r['seconds'] for r in calls),3))
if __name__=='__main__':print({k:v for k,v in run(Path(sys.argv[1]),'--live' in sys.argv).items() if k!='trace'})
