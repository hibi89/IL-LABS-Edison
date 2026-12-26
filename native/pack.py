"""Build the local manifest on top of measured files, never generate scores."""
import hashlib,json,re
from pathlib import Path

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def save(out, item, tested_commit, components, arms, files):
    """Paths in files are relative to out. Call only after ensuring a synthetic, no-write run."""
    root=Path(out).resolve()
    items={}
    for k,v in files.items():
        p=(root/v).resolve()
        if not p.is_relative_to(root) or not p.is_file():
            raise ValueError('evidence must exist inside the job directory')
        items[k]={'path':p.relative_to(root).as_posix(),'sha256':digest(p)}
    if set(arms)!=set(item['comparison']):
        raise ValueError('arms')
    manifest=dict(schema=1,id=item['id'],state='MEASURED',tested_commit=tested_commit,
                  synthetic=True,external_writes=0,components=components,arms=arms,artifacts=items)
    _write(root,manifest)

def unfinished(out, lane, reason, state='PARTIAL'):
    if state not in ('BLOCKED','FAIL','PARTIAL','NOT_RUN') or not reason.strip():
        raise ValueError('incomplete status needs a reason')
    _write(Path(out),dict(schema=1,id=lane,state=state,reason=reason))

def _write(root,data):
    with (root/'manifest.json').open('x',encoding='utf-8',newline='\n') as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write('\n')
