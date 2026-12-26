import sys, hashlib, json, time, subprocess as sp, psutil, os, re
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
track,tag=sys.argv[1:]
assert track in ('05','01') and re.fullmatch('dev[0-9]+',tag)
out=root/'.runs/need-v2'/track/tag
out.mkdir(parents=True)
local=root/'.local'
exe=local/'05/Scripts/python.exe' if track=='05' else Path(sys.executable)
tool,key=(local/'src/autoQA/src/ast.ts','FD41431C26135E77ACCCF0622FA2E305D2B4229C473725C45BDF14EA814B5D41') if track=='05' else (local/'waza.exe','9E35B19E88054418C949183EAF5EE74FDBA034AE812815D1225922EC48FD56CB')
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(tool).upper()==key
(out/'lock.json').write_text(json.dumps({p.name:digest(p) for p in [tool,*here.glob('*.*')]}))
psutil.Process().cpu_affinity([0,1])
env={k:v for k,v in os.environ.items() if k.upper() in 'PATH SYSTEMROOT WINDIR COMSPEC TEMP TMP USERPROFILE LOCALAPPDATA APPDATA PATHEXT SYSTEMDRIVE PROGRAMFILES'.split()}
env.update(PYTHONUTF8='1',DO_NOT_TRACK='1',OTEL_SDK_DISABLED='true')
with (out/'log.txt').open('wb') as f:
    p=sp.Popen([exe,'-B','-u',here/('dev'+track+'.py')],cwd=out,env=env,stdout=f,stderr=sp.STDOUT)
    proc=psutil.Process(p.pid)
    peak=0
    while p.poll() is None:
        try:
            group=[proc,*proc.children(recursive=True)]
            rss=sum(child.memory_info().rss for child in group)
            peak=max(peak,rss)
            if rss>2**31:
                for child in reversed(group):child.kill()
                raise MemoryError
        except psutil.NoSuchProcess:pass
        time.sleep(.08)
(out/'monitor.json').write_text(json.dumps(dict(peak=peak,exit=p.returncode)))
print((out/'log.txt').read_text(errors='replace')[-1300:])
sys.exit(p.returncode)

