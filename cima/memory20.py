"""Counterfactual clause bank. Synthetic training labels only. No holdout IDs."""
from collections import defaultdict
from itertools import combinations
from functools import lru_cache
import re,unicodedata,math,random

def normalize(x):
    return re.sub('[^0-9가-힣a-z]','',unicodedata.normalize('NFKC',x).lower())

def fragments(text):
    return [s.strip() for s in re.split(r'[.?!。;\n]+',text) if normalize(s)]

@lru_cache(4096)
def grams(text):
    x=normalize(text)
    return frozenset(x[i:i+n] for n in (2,3,4) for i in range(len(x)-n+1))

@lru_cache(65536)
def similarity(a,b):
    left=grams(a);right=grams(b)
    if not left or not right:return 0.0
    return len(left&right)/math.sqrt(len(left)*len(right))

def mine(records):
    """Infer decision-changing clauses within a family of paired examples.
    An axis qualifies only if flipping its phrase while holding the others
    fixed can change an outcome and never moves in both directions.
    """
    groups=defaultdict(list)
    for row in records:groups[row['family']].append(row)
    atoms=[]
    for family,rows in sorted(groups.items()):
        grid={tuple(fragments(r['text'])):r['gold'] for r in rows}
        contrasts=defaultdict(list)
        for left,right in combinations(sorted(grid),2):
            a,b=left,right
            while a and b and a[0]==b[0]:a,b=a[1:],b[1:]
            while a and b and a[-1]==b[-1]:a,b=a[:-1],b[:-1]
            if not a or not b:continue
            contrasts[('. '.join(a),'. '.join(b))].append(grid[right]-grid[left])
        for pair,diffs in sorted(contrasts.items()):
            phrase=list(pair)
            if len(diffs)<3 or not any(diffs) or (1 in diffs and -1 in diffs):continue
            effect=sum(diffs)/len(diffs)
            if effect<0:phrase.reverse()
            atoms.append(dict(family=family,axis='state' if abs(effect)>=.5 else 'need',
                              positive=phrase[1],negative=phrase[0],pairs=len(diffs),impact=abs(effect)))
    return atoms

def keep(atoms,mode='select',cap=18,seed=31):
    if mode=='off':return []
    if mode=='all':return list(atoms)
    if cap<0:raise ValueError('cap')
    if mode=='recent':return list(atoms[-cap:]) if cap else []
    if mode=='random':return random.Random(seed).sample(atoms,min(cap,len(atoms)))
    if mode!='select':raise ValueError('mode')
    # Cover diverse phrase contrasts, reserving a third for strong vetoes.
    result=[]
    for axis,limit in [('state',cap//3),('need',cap-cap//3)]:
        pool=[a for a in atoms if a['axis']==axis]
        retained=[]
        while pool and len(retained)<limit:
            def value(a):
                uniqueness=1-max(((similarity(a['positive'],b['positive'])+
                                   similarity(a['negative'],b['negative']))/2 for b in retained),default=0.)
                ambiguity=similarity(a['positive'],a['negative'])
                return (uniqueness-.3*ambiguity,a['pairs'],a['positive'])
            winner=max(pool,key=value);retained.append(winner);pool.remove(winner)
        result.extend(retained)
    return result

def inspect(text,atoms):
    scores=defaultdict(list)
    for j,clause in enumerate(fragments(text)):
        for axis in ('state','need'):
            choices=[]
            for a in atoms:
                if a['axis']!=axis:continue
                pos=similarity(clause,a['positive']);neg=similarity(clause,a['negative'])
                strength=abs(pos-neg)
                if strength:choices.append((strength,pos-neg,a['positive'] if pos>neg else a['negative']))
            if choices:
                z=max(choices)
                scores[axis].append((z[0],j,z[1],clause,z[2]))
    summary={}
    for axis in ('state','need'):
        votes=scores[axis]
        best=max(votes,default=None)
        recent=max(votes,key=lambda t:t[1],default=None)
        summary[axis]=None if best is None else dict(score=round(best[2],5),last=round(recent[2],5),
            observed=best[3],matched=best[4],conflict=any(r[2]*best[2]<0 for r in votes))
    return summary

def features(reading):
    a,b=(reading[k] for k in ('state','need'))
    s=a['score'] if a else 0;n=b['score'] if b else 0
    return dict(unresolved=int(s>0),resolved=int(s<0),need=int(n>0),flexible=int(n<0),
        late_open=int(a is not None and a['last']>0),late_closed=int(a is not None and a['last']<0),
        contradiction=int(any(x and x['conflict'] for x in (a,b))),
        known=int(abs(s)>=.13 and abs(n)>=.13),strong_open=int(s>=.20),strong_need=int(n>=.20),
        recall=int(s>0 and n>0),screen=int(s>=0 and n>0))

def keyword(text):
    # Transparent no-model control retained from 1.2.
    return int(any(s in text for s in ('오늘','금일','못','불가','안 돼')) and
               not any(s in text for s in ('해결했','끝났','괜찮','정상화')))

def coach(records,mode='select',cap=18,seed=31):
    return keep(mine(records),mode,cap,seed)

def grouped(records,mode='select',cap=18,seed=31):
    """Out-of-family features only. Each excluded fold is rebuilt."""
    result={}
    for family in sorted({r['family'] for r in records}):
        bank=coach([r for r in records if r['family']!=family],mode,cap,seed)
        for row in records:
            if row['family']==family:result[row['uid']]=features(inspect(row['text'],bank))
    return result
