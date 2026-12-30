"""CIMA 1.2. Synthetic local calls, one role at a time. No user input."""
import json,random,time,math,os,sys
from pathlib import Path
import model,engine,fresh,lab

QUESTIONS={
    'triage':'현재 고객의 작업이 완전히 막혔거나 오늘 안에 처리해야 하고, 이미 해결되지는 않았으면 1.',
    'blocked':'현재 고객이 작업을 전혀 진행할 수 없으면 1. 불편하지만 계속 가능하면 0.',
    'deadline':'신청자가 오늘 안에 처리가 필요하다고 하면 1. 다음 날 이후나 기한이 없으면 0.',
    'open':'문의가 아직 해결되지 않았으면 1. 이미 해결됐으면 0.'}
ROLE={'order':['history','approval','return'],'help':list(QUESTIONS)}
PIN='0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0'

def inputs(task,split):
    if task not in ROLE or split not in ('dev','test'):raise ValueError('unknown split')
    if task=='order' and split=='dev':raise ValueError('use previous observations')
    rng=random.Random('edison12/714/'+task+split)
    data=[]
    if task=='help':
        # Every triple is crossed within each family; labels are never sent.
        families=[
          ('파일을 못 열어요','파일은 잘 열려요','오늘 중으로 부탁해요','다음 주여도 돼요','방금 해결했습니다','아직 답을 기다려요'),
          ('로그인이 안 돼 일을 못 해요','접속은 느리지만 돼요','오늘까지 필요해요','내일 확인해 주세요','이젠 괜찮습니다','문제가 남았습니다'),
          ('출력이 멈춰 진행 불가예요','인쇄는 계속 가능합니다','오늘 마감입니다','기한은 없습니다','조치가 끝났어요','해결을 부탁해요'),
          ('전송 자체가 안 됩니다','우회해서 전송 중입니다','금일 안에 필요합니다','모레까지면 됩니다','정상화됐습니다','처리 전입니다'),
          ('저장이 막혀 다음 단계로 갈 수 없어요','경고가 떠도 저장은 됩니다','해가 지기 전까지 꼭 해주세요','이번 주 말까지 여유 있어요','다시 해 보니 다 풀렸네요','다시 해 봐도 그대로예요'),
          ('결제 화면을 넘길 방법이 없어요','다른 카드로 일단 결제하고 있어요','내일로 넘어가면 안 됩니다','오늘은 안 해도 됩니다','방금 잘 돼서 요청 거둘게요','지금도 확인이 필요합니다'),
          ('예약 버튼이 먹통이라 한 건도 못 잡아요','예약 자체는 돼요','오늘 퇴근 전이 한계예요','내일까지 기다릴 수 있어요','원인 찾아서 제가 고쳤어요','아직 손쓸 방법을 못 찾았어요'),
          ('인증을 못 해 아예 시작도 못 해요','인증이 번거로워도 되긴 해요','오늘 자정이 지나면 늦어요','서두르지 않으셔도 돼요','이제 도움 안 주셔도 돼요','아직 답이 없네요'),
          ('동기화가 멈춰 후속 업무가 전부 중단됐어요','수동으로 계속 작업은 하고 있어요','오늘 안에 끝내야 합니다','내일 오후면 충분합니다','방금 정상으로 돌아왔습니다','달라진 게 없습니다'),
          ('접수가 한 건도 안 돼요','접수는 가능한 상태예요','금일 영업 종료가 마감입니다','급한 일은 아니에요','직접 해결했으니 잊어 주세요','조치가 여전히 필요해요')]
        for f in (range(4) if split=='dev' else range(4,10)):
            for i in range(8):
                s=families[f]
                data.append(dict(id=len(data),family=f,text='. '.join([s[int(not i&1)],s[2+int(not i&2)],s[4+int(bool(i&4))]])+'.'))
    else:
        for i in range(48):
            n=rng.randint(5,9) if i<16 else rng.randint(15,26)
            a,b=rng.sample('KLMNPQ',2);p=[a]*n
            if i%4==1:p[-1]=b
            if i%4>=2:p[rng.randint(1,n-2)]=b
            bill=6170+i
            data.append(dict(id=i,path=''.join(p),bill=bill,paid=bill+int(bool(i&4)),approval=n-int(bool(i&8))))
    rng.shuffle(data)
    return data

def ask(role,batch):
    if role not in QUESTIONS:return model.ask(role,batch)
    prompt=QUESTIONS[role]+' 각 행의 마지막 상태를 반영해. 그 외는 0. 네 행 순서대로 숫자 배열만 출력.\n'
    prompt+='\n'.join(x['text'] for x in batch)
    start=time.monotonic()
    out=model.request('generate',dict(model=model.NAME,prompt=prompt,stream=False,
        format={'type':'array','minItems':4,'maxItems':4,'items':{'type':'integer','enum':[0,1]}},
        options=dict(num_ctx=2048,num_thread=3,num_predict=40,temperature=0,seed=17)))
    return dict(role=role,ids=[x['id'] for x in batch],values=json.loads(out['response']),
        tokens=out['prompt_eval_count']+out['eval_count'],seconds=round(time.monotonic()-start,3))

def check(r,role,batch):
    if r['role']!=role or r['ids']!=[x['id'] for x in batch]:raise ValueError('batch mismatch')
    if len(r['values'])!=4 or any(type(v)!=int or v not in (0,1) for v in r['values']):raise ValueError('bad output')
    if not 0<=r['seconds']<math.inf or type(r['tokens'])!=int or not 0<r['tokens']<=2048:raise ValueError('usage')

def collect(root,task,split,live=False,seal='training'):
    data=inputs(task,split)
    folder=root/(task+'-'+split)
    if live:folder.mkdir(parents=True,exist_ok=True)
    header=dict(task=task,split=split,model=PIN,inputs=engine.digest(data),seal=seal,
                code=engine.digest([Path(m.__file__).read_text(encoding='utf8') for m in (model,sys.modules[__name__])]))
    lab.publish(folder/'plan.json',lab.encode(header),not live)
    rows=[]
    for j in range(0,len(data),4):
        batch=data[j:j+4]
        for role in ROLE[task]:
            f=folder/(str(j)+'-'+role+'.json')
            if not f.exists() and live:
                if (root/'STOP').exists() or sum(x['tokens'] for x in rows)+2048>24576:raise RuntimeError('pause')
                ticket=f.with_suffix('.attempt')
                with ticket.open('x') as fp:fp.write('started')
                r=ask(role,batch)
                check(r,role,batch)
                lab.publish(f,lab.encode(r))
                print(task,split,j,role,r['seconds'],flush=True)
            r=json.loads(f.read_bytes());check(r,role,batch);rows.append(r)
    return data,rows

def local():
    if not any(m['name']==model.NAME and m['digest']==PIN and not m.get('remote_host') and not m.get('remote_model')
               for m in model.request('tags')['models']):raise ValueError('local model mismatch')
    import warmup
    warmup.preload()

if __name__=='__main__':
    root=Path(sys.argv[1])
    local()
    collect(root,'help','dev',True)
