"""Explore a new correction on the saved forecasts. These data are already known."""
from argparse import ArgumentParser
from datetime import datetime
from math import isfinite
from common import ROOT,read,put
from run import validate,dump_csv
from replay import evaluate,NAMES
if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--window',type=int,default=12)
    p.add_argument('--threshold',type=float,default=2.5)
    p.add_argument('--clip',type=float,default=10.)
    args=p.parse_args()
    if args.window%2 or not 4<=args.window<=100 or not 0<=args.threshold<=60 or not 0<args.clip<=120:
        p.error('Use an even window (4..100), threshold 0..60 and clip above 0 up to 120.')
    frozen=ROOT/'frozen/v2'
    source=ROOT/'design/plan2.json'
    validate(frozen,source)
    plan=read(source)
    plan['policy']=vars(args)
    result,rows=evaluate(frozen,plan)
    folder=ROOT/'runs'/('trial-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    folder.mkdir(parents=True,exist_ok=False)
    put(folder/'settings.json',plan)
    put(folder/'metrics.json',result)
    dump_csv(folder/'replay.csv',rows)
    print('Known synthetic data. Trial only. MAE minutes.')
    print('scenario                   A        S        B        C')
    for key,r in result['overall'].items():
        print(key.ljust(18),*(f"{r[arm]['mae']:8.3f}" for arm in 'ASBC'))
    print(folder)
