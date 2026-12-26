from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from native.bench import *
import itertools,threading,http.server
import playwright
from ag_ui.core import RunStartedEvent,RunFinishedEvent,StateSnapshotEvent,StateDeltaEvent,EventType
chrome=Path(os.environ['LOCALAPPDATA'])/'ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe'

def generate(rng):
    for kind in ['normal','refused','stale','gap','duplicate','page','cache','foreign','return','delay','reconnect','event_only','reverse','gapstale']:
        rid=str(rng.randrange(100000,999999))
        for width,t in itertools.product([390,768,1366],[1,7]):
            late=t>5
            missing=kind in ['gap','page','cache','foreign','gapstale'] or (kind in ['delay','reconnect'] and not late)
            disagree=kind in ['stale','refused','event_only'] or (kind=='return' and late)
            truth=('HOLD' if missing else 'INVESTIGATE') if late and (missing or disagree) else ('WAIT' if missing or disagree else 'DONE')
            seq=[1,2]
            if kind in ['gap','reconnect']:seq=[1,3]+([2] if late and kind=='reconnect' else [])
            if kind=='duplicate':seq.append(2)
            if kind=='cache':seq=[]
            if kind=='reverse':seq=[2,1,2]
            if kind=='gapstale':seq=[1,4]
            yield kind,dict(run=rid,thread='local',width=width,t=t,seq=seq,
                dom='DONE',rev=1 if kind in ('stale','gapstale') else 2,
                api='DENY' if kind=='refused' else 'DONE',event='DENY' if kind=='event_only' else 'DONE',
                ledger='RETURN' if kind=='return' and late else ('DENY' if kind=='refused' else 'DONE'),
                org=2 if kind=='foreign' else 1,complete=kind!='page' and not(kind=='delay' and not late)),truth

def setup(data,env):
    class Page(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            key=self.path.split('/')[-1]
            if key=='blank':html='<p>blank</p>'
            elif key.isdigit() and int(key)<len(data):
                p=data[int(key)]
                if '/api/' in self.path:html=p['api']
                else:
                    html=f"""<div>Order {p['run']} t={p['t']} evidence={p['complete']}</div>
                    <output></output><script>fetch('/api/{key}').then(r=>r.text()).then(x=>{{
                    document.querySelector('output').textContent=x
                    document.body.insertAdjacentHTML('beforeend','<button>{p["dom"]} v{p["rev"]}</button>')
                    console.log("observed")}})</script>"""
            else:self.send_error(404);return
            self.send_response(200)
            self.send_header('Content-Type','text/html')
            self.end_headers()
            self.wfile.write(html.encode())
    write('cases.json',data)
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),Page) as srv:
        thread=threading.Thread(target=srv.serve_forever,daemon=True)
        thread.start()
        try:
            subprocess.run(['node',Path(__file__).with_name('look.mjs'),Path(playwright.__file__).parent/'driver/package/index.js',
                SRC/'autoQA/src/ast.ts',chrome,f'http://127.0.0.1:{srv.server_port}'],timeout=500,check=True)
        finally:srv.shutdown();thread.join()
    out=json.loads(Path('browser.json').read_text(encoding='utf8'))
    env['chromium']=out['version']
    env['browser_ms']=sum(x['ms'] for x in out['seen'])
    return out['seen']

def stream(p):
    ids=dict(thread_id=p['thread'],run_id=p['run'])
    for e in [RunStartedEvent(type=EventType.RUN_STARTED,**ids)]:
        yield e.model_dump(mode='json',by_alias=True)
    for j,seq in enumerate(p['seq']):
        meta=dict(**ids,case_id=p['run'],revision=2,sequence=seq,event_time=seq*0.2,observed_time=p['t']+j/100,
                  event_id=p['run']+'-'+str(seq),state=p['event'])
        e=StateSnapshotEvent(type=EventType.STATE_SNAPSHOT,snapshot=meta) if seq==1 else StateDeltaEvent(
            type=EventType.STATE_DELTA,delta=[dict(op='replace',path='/state',value=meta)])
        yield e.model_dump(mode='json',by_alias=True)
    yield RunFinishedEvent(type=EventType.RUN_FINISHED,**ids).model_dump(mode='json',by_alias=True)

def policy(batch,a,ctx):
    for p,b in zip(batch,ctx):
        ui,rev=b['text'].split()
        events=list(stream(p)) if a in ('B','C','no_ui') else []
        rows=[e['snapshot'] if 'snapshot' in e else e['delta'][0]['value'] for e in events[1:-1]]
        seq=[r['sequence'] for r in rows]
        if a=='C':seq=sorted(set(seq))
        available=p['complete'] and p['org']==1
        if a=='A':value=ui
        elif a=='S':value=ui if b['api']==ui else ('WAIT' if p['t']<=5 else 'INVESTIGATE')
        else:
            gap=a!='no_events' and (not seq or seq!=list(range(1,max(seq)+1)))
            conflict=(a!='no_ui' and (rev!='v2' or ui!=b['api'])) or b['api']!=p['ledger'] or any(r['state']!=b['api'] for r in rows)
            value='HOLD' if gap or not available else ('INVESTIGATE' if conflict else 'DONE')
            if p['t']<=5 and value!='DONE':value='WAIT'
        yield dict(value=value,trace=[b,[events,seq],dict(visible=p['ledger'] if available else None,complete=available,at=p['t'])])

if __name__=='__main__':
    run('05',generate,policy,lambda:['8cb0988 DOM only',version('ag-ui-protocol')],['no_events','no_ui'],setup)
