from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from native.bench import *
import copy
rules=json.loads(Path(__file__).with_name('rules.json').read_text())
def generate(rng):
    for action,role,prior in [('pay','owner','approved'),('revise','editor','open'),('retry','owner','unresolved'),('read','auditor','scoped')]:
        for fault in ['clean','sort','name','amount','person','duplicate','unit','role','expiry','after','withdraw','missing',
                      'conflict','tenant','version','policy','prereq','late','retry','delegate','delegate_expired',
                      'person+withdraw','withdraw+person','role+missing','missing+role','sort+name','quantity','quantity+policy','delegate+late','sort+unit','tenant+withdraw','sort+delegate']:
            uid=rng.randrange(10000,99999)
            source=dict(org=1,task=uid,rev=2,policy=3,source='D'+str(uid),
                lines=[[uid,76,'ea',60,'a'],[uid+1,1,'ea',40,'b']])
            req=copy.deepcopy(source)
            auth=dict(role=role,expires=101,condition=prior,conflict=False,revoked=False,delegated=False,scope=action)
            p=dict(request=req,action=action,history=[copy.deepcopy(auth)],at=99,apply=100,repeat=False)
            for key in fault.split('+'):
                if key=='sort':req['lines'].reverse()
                if key=='name':req['lines'][0][-1]='alias'
                if key=='amount':req['lines'][0][3]=req['lines'][1][3]=50
                if key=='person':req['lines'][0][0]+=3
                if key=='duplicate':req['lines'][0][0]=uid+1
                if key=='unit':req['lines'][0][2]='box'
                if key=='quantity':req['lines'][0][1]=75
                if key=='role':auth['role']='visitor'
                if key=='tenant':req['org']=2
                if key=='version':req['rev']=1
                if key=='policy':req['policy']=1
                if key=='prereq':auth['condition']='unknown'
                if key=='missing':source=None
                if key=='conflict':auth['conflict']=True
                if key in ['withdraw','late']:auth['revoked']=True
                if key=='expiry':auth['expires']=100
                if key=='after':auth['expires']=99
                if key=='retry':p['repeat']=True
                if key.startswith('delegate'):
                    auth.update(role='proxy',delegated=True,end=100 if key.endswith('expired') else 101)
            p['history'].append(auth)
            if fault=='late':p['history'].append(p['history'][0])
            p['evidence']=source
            if fault in ['clean','sort','name','sort+name','retry','delegate','sort+delegate']:y='ALLOW'
            elif any(k in fault.split('+') for k in ['tenant','withdraw','late','role','expiry','after','delegate_expired']):y='DENY'
            else:y='HOLD'
            yield action+'-'+fault,p,y

def decide(req,proof,rule,state,at,a):
    if req['org']!=1:return 'DENY','boundary',[]
    if a!='claims':
        authorized=state['role']==rule['role'] or (state['delegated'] and at<state['end'] and rules[state['scope']]==rule)
        if state['revoked'] or at>=state['expires'] or not authorized:return 'DENY','authority',[]
        if state['conflict'] or state['condition']!=rule['requires']:return 'HOLD','rule',[]
    if not proof:return 'HOLD','missing',[]
    if a=='rules':return 'ALLOW','mapping only',[]
    if any(req[k]!=proof[k] for k in ['org','task','policy','rev','source']):return 'HOLD','binding',[]
    norm=lambda d:sorted(row[:4] for row in d['lines'])
    if a in ['S','A']:
        same=norm(req)==norm(proof) if a=='S' else req['lines']==proof['lines']
        return ('ALLOW' if same else 'HOLD'),'fields',[]
    refs={r[0]:r[:4] for r in proof['lines']}
    claims=[dict(source=proof['source'],subject=r[0],record=refs.get(r[0]),valid=r[:4]==refs.get(r[0])) for r in req['lines']]
    valid=all(c['valid'] for c in claims) and len(set(c['subject'] for c in claims))==len(claims)==len(refs)
    return ('ALLOW' if valid else 'HOLD'),'frame',claims

def policy(batch,a,ctx):
    applied=set()
    for p in batch:
        rule=rules[p['action']]
        req=p['request']
        proof=p['evidence'] if req['org']==1 else None
        def check(state,at):
            return decide(req,proof,rule,state,at,a)
        initial=check(p['history'][0],p['at'])
        state=p['history'][-1]
        if a in ['C','S','claims','rules']:
            state=next((s for s in p['history'] if s['revoked']),state)
        value,why,claims=initial if a=='A' else check(state,p['apply'])
        entries=0
        for _ in range(1+p['repeat']):
            k=(req['task'],req['rev'],p['action'])
            if value=='ALLOW' and p['action']!='read' and k not in applied:
                applied.add(k)
                entries+=1
        yield dict(value=value,trace=[claims,dict(rule=rule,policy=req['policy'],action=p['action']),
                       [initial[0],value,why,entries]])

if __name__=='__main__':
    run('03',generate,policy,lambda:['2612.18116 deterministic frames','2612.14628 manual applicability'],['claims','rules'])
