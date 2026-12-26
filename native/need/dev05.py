import http.server as http,threading,subprocess,json,os,time,hashlib
from pathlib import Path
import playwright
from ag_ui.core import StateSnapshotEvent
here=Path(__file__).resolve().parent
local=here.parents[1]/'.local'
risk='conflict session tenant old page partial gap tail'.split()
normal='DONE WAIT DENY CANCEL'.split()*2
recover='rejoin reverse repeat slow mixed late retry missing'.split()
cases=risk+normal+recover
states=['DONE']*8+normal+['DONE']*8
def fixture(i,late):
    kind=cases[i]
    state=states[i]
    ids=[1,2]
    if kind in ['gap','tail']:ids=[2] if kind=='gap' else [1]
    if kind in recover:
        ids=([[1],[2],[1,1],[],[2,2],[],[1],[2]][i-16] if not late else
             [[2],[1],[2,2],[1,2],[1,2],[2,1],[1,2],[1]][i-16])
    elif late:ids=[]
    result=[]
    for j in ids:
        obj=dict(session=i+100+(kind=='session'),org=1+(kind=='tenant'),seq=j,state=state,rev=3)
        result.append(dict(type='STATE_SNAPSHOT',snapshot=obj))
    if kind=='conflict' and not late:
        result.append(dict(type='STATE_SNAPSHOT',snapshot=dict(obj,state='DENY')))
    return result

wire=[[[i,m] for i in range(24) for m in fixture(i,k)] for k in [False,True]]
ledger=[dict(state='RETURN' if k=='partial' else states[i],complete=k!='page',rev=3,last=2) for i,k in enumerate(cases)]
dom=[f'{i} {s} {2 if i==3 else 3}' for i,s in enumerate(states)]
def save(name,data):
    b=json.dumps(data).encode()
    Path(name+'.json').write_bytes(b)
    print(name,hashlib.sha256(b).hexdigest())
save('input',[wire,ledger,states,dom])
html=''.join('<button>'+s+'</button>' for s in dom)+"""
<script>window.start=()=>{
 window.zero=performance.now();window.links=0;window.received=[];
 function connect(n){
 const e=new EventSource('/feed'+n)
 e.onopen=()=>window.links++
 e.onmessage=x=>window.received.push(...JSON.parse(x.data))
 e.onerror=()=>{e.close();if(!n)setTimeout(()=>connect(1),2700)}
 }
 connect(0)
}</script>"""
class Server(http.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        feed=self.path.startswith('/feed')
        self.send_response(200)
        self.send_header('Content-Type','text/event-stream' if feed else 'text/html')
        self.end_headers()
        if not feed:
            self.wfile.write((html if self.path=='/' else 'blank').encode())
        else:
            self.wfile.write(('data: '+json.dumps(wire[int(self.path[-1])])+'\n\n').encode())
            self.wfile.flush()
            time.sleep(.2)
chrome=Path(os.environ['LOCALAPPDATA'])/'ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe'
with http.ThreadingHTTPServer(('127.0.0.1',0),Server) as srv:
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    subprocess.run(['node',here/'watch.mjs',Path(playwright.__file__).parent/'driver/package/index.js',
                    local/'src/autoQA/src/ast.ts',chrome,f'http://127.0.0.1:{srv.server_port}'],check=True,timeout=220)
    srv.shutdown()
def decide(i,text,events,ag):
    _,ui,rev=text.split()
    L=ledger[i]
    if not L['complete'] or int(rev)!=L['rev'] or ui!=states[i] or ui!=L['state']:return 'HOLD'
    seen={}
    for m in events:
        if ag:
            obj=StateSnapshotEvent.model_validate(m).snapshot
        else:
            assert m.get('type')=='STATE_SNAPSHOT' and isinstance(m.get('snapshot'),dict)
            obj=m['snapshot']
        if (obj['session'],obj['org'],obj['state'],obj['rev'])!=(100+i,1,ui,int(rev)):return 'HOLD'
        seen[obj['seq']]=obj
    return ui if set(seen)==set(range(1,L['last']+1)) else 'HOLD'
rows=[]
for line in Path('browser.jsonl').read_text().splitlines():
    obs=json.loads(line)
    early=obs['t']==1
    assert obs['events']==(wire[0] if early else wire[0]+wire[1])
    for i,k in enumerate(cases):
        ev=[m for j,m in obs['events'] if j==i]
        a,b=obs['a'][i],obs['b'][i]
        assert int(a.split()[0])==int(b.split()[0])==i
        gold='HOLD' if i<8 or (i>=16 and early) else states[i]
        vals=dict(A=a.split()[1] if a.split()[1]==states[i] else 'HOLD',S=decide(i,a,ev,False),
            noAuto=decide(i,a,ev,True),noAG=decide(i,b,ev,False),C=decide(i,b,ev,True),Xpass='DONE',Xhold='HOLD')
        rows.append([obs['rep'],obs['width'],obs['t'],i,gold,vals])
assert len(rows)==648
save('scores',rows)
scores={key:[len({i for _,_,_,i,g,v in rows if i//8==j and v[key]!=g}) for j in range(3)] for key in vals}
assert scores['Xpass'][0]==8 and scores['Xhold'][1]==8
save('summary',scores)
print(scores)

