from pathlib import Path
import json,statistics,sys,collections,re
run=sys.argv[1]
if not re.fullmatch('[a-zA-Z0-9_-]{1,63}',run):raise ValueError('run id')
base=Path('.runs')/run/'native'
from audit_all import audit
audit(base)
def read(p):return json.loads(p.read_text(encoding='utf8'))
def rows(p):
    with p.open(encoding='utf8') as f:
        for line in f:yield json.loads(line)
def write(name,d):
    with Path('.local/'+name+'.json').open('x',encoding='utf8',newline='\n') as stream:
        stream.write(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
def measures(err):
    a=sorted(abs(e) for e in err)
    return dict(n=len(a),mae=round(statistics.mean(a),5),median=round(statistics.median(a),4),p95=round(a[int((len(a)-1)*.95)],4),
                under_gt5=sum(e>5 for e in err),over_gt5=sum(e< -5 for e in err))
summary={}
for lane in ['04','01','03','02','05','06','07']:
    d=base/lane
    assert (d/'manifest.json').is_file()
    env=read(d/'environment.json')
    lim=read(d/'limits.json')
    man=read(d/'manifest.json')
    assert man['state']=='MEASURED'
    arms=lim['arms']
    data=list(rows(d/'private.jsonl'))
    gold=list(rows(d/'oracle.jsonl'))
    index=list(rows(d/'inputs.jsonl'))
    n=len(gold)
    full=list(rows(d/'scores.jsonl'))
    if (d/'additional.jsonl').exists():full+=list(rows(d/'additional.jsonl'))
    assert len(full)==n*len(arms)
    summary[lane]=item=dict(components=man['components'],sha=arms['A']['inputs_sha256'],n=n,families=env['families'],seed=env['seed'],
      setup_s=round(env['setup_s'],4),elapsed_s=round(lim['elapsed_s'],4),peak=lim['peak_MiB'],commit=env['commit'],
      plan=env['plan'],arms={},environment={k:env[k] for k in ['cpu','os','node','python']})
    print(lane,n,env['families'],item['peak'],item['elapsed_s'])
    bad={}
    for a in ['A','S','B','C']+sorted(set(arms)-set('ASBC')):
        stats=arms[a]
        rr=[r for r in full if r['arm']==a]
        bad[a]={i for i,r in enumerate(rr) if r['outcome'] in ['FAIL','HOLD_BAD']}
        wrong=[i for i in bad[a] if rr[i]['predicted'] not in ['HOLD','WAIT','DENY','INVESTIGATE']]
        st=item['arms'][a]={k:v for k,v in stats.items() if k!='inputs_sha256'}
        if lane!='07':st['wrong_nonhold']=len(wrong)
        st.update(ms=round(st.pop('wall_s')*1000,4))
        if lane=='07':
            groups=collections.defaultdict(list)
            for p,r in zip(data,rr):
                if r['actual'] is None:continue
                e=r['actual']-r['predicted']
                for key in ['all_rows',p['profile'],'seed'+str(p['seed'])+'/'+p['profile'],'kind/'+p['kind']+'/'+p['profile']]:
                    groups[key].append(e)
                if p['profile']=='burst' and p['idx']>=160:groups['recovery'].append(e)
            st['continuous']={k:measures(v) for k,v in groups.items()}
            print(a,st['failures'],st['pending'],{k:round(v['mae'],3) for k,v in st['continuous'].items() if '/' not in k})
        else:
            print(a,st['failures'],st['false_complete'],st['overhold'],len(wrong),st['ms'],[index[j]['family_id'] for j in sorted(bad[a])[:5]] if lane!='02' else '')
        if a in 'BC':
            for b in 'AS':
                st[b+'_shared']=len(bad[a]&bad[b])
    keys={'04':['sql'],'01':['operation_counts'],'02':['metrics','cost'],'05':['browser_ms','chromium'],
          '06':['clean','verbatim','dtype','voice','dialog_s'],'07':['bytes','read_s','init_s','store_s','recovery_s','on_replay_s']}.get(lane,[])
    item['detail']={k:env[k] for k in keys}
    if lane=='01':
        for a in arms:
            calls=[r['record'] for r in rows(d/'calls.jsonl') if r['arm']==a]
            item['arms'][a]['calls']=dict(collections.Counter(k for x in calls for k,_ in x['calls']))
    if lane=='05':
        m=[r['record']['ms'] for r in rows(d/'browser.jsonl') if r['arm']=='A']
        item['detail']['median_ms']=statistics.median(m)
    if lane=='06':
        for a in arms:
            turns=[r['record'] for r in rows(d/'turns.jsonl') if r['arm']==a]
            item['arms'][a].update(reask=sum(not v[3] for v in turns),duplicate=sum(v[4]>1 for v in turns))
    if lane=='07':item['detail']['children']=len(env['tracking'])
    print(str(item['detail'])[:1300])
write('public-'+run,summary)
