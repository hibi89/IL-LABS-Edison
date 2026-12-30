"""Timing is local. Check complete search histories before comparing wall time."""
import cycle,time,statistics
from collections import Counter

def main():
    timings=[[],[]]
    for i in range(6):
        result=[]
        for flag in (i%2,1-i%2):
            start=time.perf_counter()
            result.append(cycle.design('queue',2413,512,8,True,flag))
            timings[flag].append(time.perf_counter()-start)
        if result[0]!=result[1]:raise ValueError('optimization changed result')
    print('uncached / cached medians',*[round(statistics.median(t),4) for t in timings],flush=True)
    counts={t:Counter() for t in cycle.TASKS}
    for seed in range(101,121):
        frozen=cycle.freeze(seed,128,5)
        for task,result in cycle.evaluate(frozen).items():
            c=counts[task]
            a,b=[p['champion'] for p in frozen[task]]
            c['same']+=int(a==b)
            c['benefit']+=int(result['carry_benefit'])
            delta=result['scores'][a]['correct']-result['scores'][b]['correct']
            c['better' if delta>0 else 'worse' if delta<0 else 'tie']+=1
            c['cheaper']+=int(result['costs'][0]<result['costs'][1])
    print(counts)
if __name__=='__main__':main()
