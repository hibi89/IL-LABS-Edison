"""Validate the shape and local artifact digests of a native observation package.
The validator cannot decide whether a tool was actually used or a result is true.
"""
import hashlib,json,math,re
from pathlib import Path

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def require(ok,why):
    if not ok:raise ValueError(why)

def check(path,entry):
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError('symlink evidence root')
    if not path.is_file():return {'state':'NOT_RUN','reason':'no native manifest'}
    d=json.loads(path.read_text(encoding='utf-8-sig'))
    require(d['schema']==1 and d['id']==entry['id'],'wrong suite')
    if d['state'] in ('BLOCKED','PARTIAL','NOT_RUN','FAIL'):
        require(isinstance(d['reason'],str) and bool(d['reason'].strip()),'missing blocker')
        return {'state':d['state'],'reason':d['reason'][:320]}
    require(d['state']=='MEASURED','unknown native state')
    require(d['synthetic'] is True and d['external_writes']==0,'scope')
    require(re.fullmatch('[0-9a-f]{40}',d['tested_commit']),'missing tested commit')
    require(isinstance(d['components'],dict) and set(d['components'])==set(entry['combo']),'component list')
    for tag,comp in d['components'].items():
        require(comp['mode']==entry['required_modes'][tag], 'wrong evidence level for '+tag)
        require(isinstance(comp['version'],str) and bool(comp['version'].strip()),'component version')
    require(set(d['arms'])==set(entry['comparison']),'comparison arms')
    expected=None
    for arm,meta in d['arms'].items():
        require(re.fullmatch('[0-9a-f]{64}',meta['inputs_sha256']),'input digest')
        require(type(meta['cases']) is int and meta['cases']>0,'bad cases')
        pair=(meta['inputs_sha256'],meta['cases'])
        if expected is None:expected=pair
        require(expected==pair,'unequal inputs or denominator')
        require(type(meta['failures']) is int and 0<=meta['failures']<=meta['cases'],'failure accounting')
        require(type(meta['wall_s']) in (int,float) and math.isfinite(meta['wall_s']) and meta['wall_s']>=0,'duration')
    required={'inputs','ledger-of-scores','environment','limits','regressions'}|set(entry['evidence'])
    require(required<=set(d['artifacts']),'missing evidence categories')
    base=path.parent.resolve()
    seen=set()
    files={}
    for kind,item in d['artifacts'].items():
        p=Path(item['path'])
        require(not p.is_absolute() and '..' not in p.parts,'unsafe relative path')
        f=(base/p).resolve()
        require(f.is_relative_to(base) and f.is_file() and f!=path.resolve() and f.stat().st_size>0,'missing artifact')
        require(f not in seen,'repeated path')
        seen.add(f)
        files[kind]=f
        require(sha(f)==item['sha256'],'artifact mismatch '+kind)
        if kind=='inputs':require(sha(f)==expected[0],'inputs not tied to file')
    validate_pairs(files['inputs'],files['ledger-of-scores'],d['arms'])
    return {'state':'READY_FOR_REVIEW','n':expected[1],'tested_commit':d['tested_commit'],
            'methods':{k:v['mode'] for k,v in d['components'].items()},'native_manifest_sha256':sha(path)}

def validate_pairs(inputs,ledger,arms):
    def lines(path):
        with path.open(encoding='utf-8-sig') as stream:
            for line in stream:
                if line.strip():yield json.loads(line)
    ids={}
    for r in lines(inputs):
        key=r['case_id']
        require(isinstance(key,str) and key.strip() and key not in ids,'invalid input identity')
        require(re.fullmatch('[0-9a-f]{64}',r['payload_sha256']),'bad input hash')
        ids[key]=r['payload_sha256']
    require(len(ids)==next(iter(arms.values()))['cases'],'input row count')
    seen={k:set() for k in arms}
    failed={k:0 for k in arms}
    for r in lines(ledger):
        key=r['case_id']
        arm=r['arm']
        require(arm in seen and key in ids and key not in seen[arm],'unknown or repeated score')
        require(ids[key]==r['payload_sha256'],'per-case mismatch')
        require(r['outcome'] in ('PASS','FAIL','HOLD_OK','HOLD_BAD','ERROR','TIMEOUT','PENDING'),'outcome')
        seen[arm].add(key)
        failed[arm]+=int(r['outcome'] in ('FAIL','HOLD_BAD','ERROR','TIMEOUT'))
    for k in arms:
        require(seen[k]==set(ids) and failed[k]==arms[k]['failures'],'score completeness or count')
