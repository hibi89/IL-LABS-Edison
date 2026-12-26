"""Prequential evaluation. No predicted or pending outcome is pushed as an observation."""
from statistics import mean
from itertools import groupby
from heapq import heappop,heappush
from common import read_rows,read
from paired import keyed
from policies import adjustment

NAMES={'steady':'평소와 동일','delayed':'전 기간 8분 지연','return':'일시 지연 후 복귀','wave':'10건마다 지연 전환','special':'특수 유형만 지연','ramp':'조금씩 지연 증가'}
def shift(profile,i,kind):
    if profile=='steady':return 0
    if profile=='delayed':return 8
    if profile=='return':return 8 if 60<=i<160 else 0
    if profile=='wave':return 8 if i//10%2 else 0
    if profile=='special':return 8 if kind=='special' else 0
    if profile=='ramp':return min(8,i//30)
    raise ValueError('unknown profile')

def replay(seed_rows,labels,profile,policy):
    observed=[];pending=[];last_seen=None;rows=[];by_kind={}
    for index,r in enumerate(seed_rows):
        at=r['at']
        # Strictly earlier release. Both A and B are evaluated on the same label.
        while pending and pending[0][0]<at:
            last_seen,_,diff,kind=heappop(pending)
            by_kind.setdefault(kind,[]).append(diff)
            observed.append(diff)
        naive,gated=adjustment(observed,policy)
        _,separate=adjustment(by_kind.get(r['kind'],[]),policy)
        if r['reason'] is not None: naive,gated,separate=0.,0.,0.
        result=dict(profile=profile,seed=r['seed'],id=r['id'],kind=r['kind'],at=at,
                    last_disclosed=last_seen,n_history=len(observed),
                    C=round(max(1.,r['pred']+separate),6),A=r['pred'],S=round(max(1.,r['pred']+naive),6),B=round(max(1.,r['pred']+gated),6))
        # Reveal ground truth only after all predictions have been made for this event.
        label=labels[r['id']]
        y=label['actual'];visible=label['visible']
        if (y is None)!=(visible is None) or (visible is not None and visible<=at):
            raise ValueError('Invalid disclosure order')
        if y is not None:
            y=y+shift(profile,index,r['kind'])
            heappush(pending,(visible,r['id'],y-r['pred'],r['kind']))
        result.update(actual=y,visible=visible)
        rows.append(result)
    return rows

def summary(rows):
    known=[r for r in rows if r['actual'] is not None]
    if not known:raise ValueError('No mature outcomes')
    d={'n':len(known),'pending':len(rows)-len(known)}
    for arm in (['A','S','B','C'] if 'C' in known[0] else ['A','S','B']):
        delta=[r['actual']-r[arm] for r in known]
        d[arm]=dict(mae=round(mean(map(abs,delta)),6),under5=sum(dx>5 for dx in delta),
                    over5=sum(dx< -5 for dx in delta),adjusted=sum(r['A']!=r[arm] for r in known))
    delta=[abs(r['actual']-r['A'])-abs(r['actual']-r['B']) for r in known]
    d.update(win=sum(x>1e-8 for x in delta),loss=sum(x< -1e-8 for x in delta))
    return d

def evaluate(source,plan):
    data=read_rows(source/'forecasts.jsonl')
    labels=keyed(read_rows(source/'outcomes.jsonl'))
    if set(keyed(data))!=set(labels):raise ValueError('Outcomes do not match forecast IDs')
    by_seed={k:sorted(v,key=lambda x:x['at']) for k,v in groupby(sorted(data,key=lambda r:r['seed']),key=lambda r:r['seed'])}
    legacy=plan['legacy_seed']
    if set(by_seed)!={legacy,*plan['evaluation_seeds']}:raise ValueError('seed set mismatch')
    for seq in by_seed.values():
        if [r['at'] for r in seq]!=list(range(0,3600*(plan['end_exclusive']-plan['first_hour']),3600)):raise ValueError('event timeline')
    control=read(source/'control.json')
    verification={}
    for profile,ref in [('steady','original'),('delayed','delayed')]:
        result=summary(replay(by_seed[legacy],labels,profile,plan['policy']))
        if not (result['n']==control['evaluated'] and result['pending']==control['pending']
              and round(result['A']['mae'],4)==control[ref]['mae']
              and result['A']['under5']==control[ref]['under_by_over_5']): raise ValueError('Control differs')
        verification[profile]=result['A']
    rows=[]; summaries={}; groups={}
    for profile in plan['profiles']:
        group=[]
        for seed in plan['evaluation_seeds']:
            trial=replay(by_seed[seed],labels,profile,plan['policy'])
            if plan['version']==1:
                for row in trial: row.pop('C')
            groups.setdefault(profile,{})[str(seed)]=summary(trial)
            group.extend(trial)
        rows.extend(group)
        summaries[profile]=summary(group)
    for profile,info in summaries.items():
        info['seeds_improved']=sum(d['A']['mae']>d['B']['mae'] for d in groups[profile].values())
    rules=plan['hold_rules']
    reasons=[]
    for mode,r in summaries.items():
        change=r['B']['mae']-r['A']['mae']
        limit=rules['steady_mae_increase_minutes'] if mode=='steady' else rules['max_other_mae_increase_minutes']
        if change>limit:reasons.append(mode)
        if mode=='delayed' and change> -rules['required_delay_improvement']:reasons.append('delay_target')
    return dict(control=verification,overall=summaries,seeds=groups,stop=reasons),rows
