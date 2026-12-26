"""Read the pinned output captures, recalculate decisions and open no production connections."""
import argparse, json, sys, csv
from pathlib import Path
from datetime import datetime
from common import ROOT, read, put, put_rows, digest
from paired import score_folder, stats, breakdown
from replay import evaluate
from report import render

def validate(folder,plan):
    manifest=read(folder/'manifest.json')
    required={'A.jsonl','B.jsonl','inputs.jsonl','truth.jsonl','forecasts.jsonl','outcomes.jsonl','control.json'}
    if set(manifest['inputs'])!=required:raise ValueError('Capture incomplete')
    for name,expected in manifest['inputs'].items():
        if digest(folder/name)!=expected:raise ValueError('Capture was modified: '+name)
    if digest(ROOT/'design/sources.json')!=manifest['source_files'] or digest(plan)!=manifest['plan']:
        raise ValueError('Plan or source version changed')
    for fname,expected in manifest['code'].items():
        if digest(ROOT/fname)!=expected:raise ValueError('Capture script changed: '+fname)

def dump_csv(path,data):
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)

def results(output,base):
    if output.exists():raise FileExistsError('Choose a new output folder')
    if output.resolve().is_relative_to(base.resolve()):raise ValueError('Leave the captures untouched')
    flags=[]
    batches=[]
    for name,file in [('v1','plan.json'),('v2','plan2.json')]:
        source=base/name
        planfile=ROOT/'design'/file
        validate(source,planfile)
        plan=read(planfile)
        batches.append((source,plan))
    if set(batches[0][1]['evaluation_seeds'])&set(batches[1][1]['evaluation_seeds']):raise ValueError('Seeds overlap')
    decisions=score_folder(batches[0][0])
    if score_folder(batches[1][0])!=decisions:raise ValueError('Discrete replay mismatch')
    report={'cases':breakdown(decisions),'datasets':{},'sources':read(ROOT/'design/sources.json')}
    report['totals']={p:stats([r for r in decisions if r['id'].startswith(p)]) for p in ['SQL','CALL']}
    output.mkdir(parents=True,exist_ok=False)
    dump_csv(output/'decisions.csv',decisions)
    for source,plan in batches:
        items,raw=evaluate(source,plan)
        report['datasets'][source.name]=items
        dump_csv(output/(source.name+'_replay.csv'),raw)
    put(output/'results.json',report)
    page=render(report,decisions)
    (output/'SOVIA_Compare_Results.html').write_text(page,encoding='utf-8')
    put(output/'checksums.json',{p.name:digest(p) for p in sorted(output.iterdir())})
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--captures',type=Path,default=ROOT/'frozen')
    p.add_argument('--out',type=Path,default=ROOT/'runs'/datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    p.add_argument('--open',action='store_true')
    a=p.parse_args()
    report=results(a.out,a.captures)
    print('Replayed 88 ledger cases / 16 dialogue cases / two batches of 2,400 forecasts')
    print(a.out.resolve()/'SOVIA_Compare_Results.html')
    if a.open:
        import webbrowser
        webbrowser.open((a.out.resolve()/'SOVIA_Compare_Results.html').as_uri())
