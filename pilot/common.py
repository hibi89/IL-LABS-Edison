from pathlib import Path
from hashlib import sha256
import json

ROOT=Path(__file__).resolve().parent
def canonical(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def fingerprint(data):
    return sha256(canonical(data).encode('utf-8')).hexdigest()
def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def put(path,data):
    with Path(path).open('x',encoding='utf-8',newline='\n') as out:
        out.write(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def read_rows(path):
    with Path(path).open(encoding='utf-8-sig') as f:
        return [json.loads(line) for line in f if line.strip()]
def put_rows(path,rows):
    with Path(path).open('x',encoding='utf-8',newline='\n') as f:
        for r in rows:f.write(canonical(r)+'\n')
def digest(file):
    return sha256(Path(file).read_bytes()).hexdigest()
