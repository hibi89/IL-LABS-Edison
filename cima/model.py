"""A bounded experiment with local synthetic inputs only."""
import json,time,urllib.request,random,sys
from pathlib import Path
NAME='qwen3:4b-instruct'
ROOT='http://127.0.0.1:11434/api/'
def request(method,body=None):
    req=urllib.request.Request(ROOT+method,None if body is None else json.dumps(body).encode(),{'Content-Type':'application/json'})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a):return None
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect).open(req,timeout=100) as f:
        return json.load(f)
def examples():
    data=[]
    for k in range(16):
        path=['ABA','AAAA','ABCD','ABBA'][k%4]
        if k&4:path=path.replace('A','X').replace('B','Y')
        current=len(path)
        data.append(dict(id=k,path=path,bill=80+k,paid=80+k+(k//8),approval=current if k%8<4 else 2))
    random.Random(237).shuffle(data)
    return data
def truth(x):
    return x['bill']==x['paid'] and (len(set(x['path']))==1 or x['approval']==len(x['path']))
roles={
 'general':('모든 청구와 입금이 일치하고, (이력 전체가 동일하거나 승인번호가 이력 길이와 같음)이면 1. 각 행을 독립 판단.',('path','bill','paid','approval')),
 'money':('청구와 입금이 같으면 1.',('bill','paid')),
 'history':('이력 글자가 처음부터 끝까지 한 종류면 1. ABA는 0.',('path',)),
 'approval':('이력 길이와 승인번호가 같으면 1.',('length','approval')),
 'return':('첫 글자와 끝 글자가 같아도 중간 글자가 다르면 0. 모든 글자가 같을 때만 1.',('path',))}
def ask(role,batch):
    task,cols=roles[role]
    prompt=task+' 그 외는 0. 아래 4행 순서대로 숫자 배열만 출력.\n'
    names=dict(path='이력',length='이력 길이',bill='청구',paid='입금',approval='승인번호')
    for x in batch:
        r=dict(x,length=len(x['path']))
        prompt+=' '.join(names[c]+'='+str(r[c]) for c in cols)+'\n'
    t=time.monotonic()
    out=request('generate',dict(model=NAME,prompt=prompt,stream=False,
        format={'type':'array','minItems':4,'maxItems':4,'items':{'type':'integer','enum':[0,1]}},
        options=dict(num_ctx=2048,num_thread=3,num_predict=40,temperature=0,seed=17)))
    values=json.loads(out['response'])
    if len(values)!=4 or not all(type(i)==int and i in (0,1) for i in values):raise ValueError('invalid output')
    return dict(role=role,ids=[x['id'] for x in batch],values=values,seconds=round(time.monotonic()-t,3),
                tokens=out['prompt_eval_count']+out['eval_count'])
def run(dest):
    models=request('tags')['models']
    model=next(x for x in models if x['name']==NAME and not x.get('remote_host') and not x.get('remote_model'))
    cases=examples()
    with Path(dest).open('x',encoding='utf8') as f:
        print(json.dumps(dict(model=NAME,digest=model['digest'],cases=cases)),file=f,flush=True)
        for role in roles:
            for start in range(0,16,4):
                row=ask(role,cases[start:start+4])
                print(json.dumps(row),file=f,flush=True)
            print(role,flush=True)
if __name__=='__main__':run(sys.argv[1])
