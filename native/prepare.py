"""Optional online acquisition of pinned public inputs. No installation or execution."""
import argparse, hashlib, json, urllib.request, zipfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
dst=root/'.local'
def read(name):
    return json.loads((root/name).read_text(encoding='utf8'))

def download(url,path,expected,blob=False):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix(path.suffix+'.part')
    def verified(p):
        if blob:
            header=('blob '+str(p.stat().st_size)).encode()+bytes(1)
            return hashlib.sha1(header+p.read_bytes()).hexdigest()==expected
        with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==expected
    if not path.exists():
        with urllib.request.urlopen(url,timeout=180) as src,tmp.open('xb') as f:
            while block:=src.read(524288):f.write(block)
        if not verified(tmp):raise ValueError('unexpected bytes '+path.name)
        tmp.rename(path)
    if not verified(path):raise ValueError('local file mismatch '+path.name)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--fetch-public',action='store_true',required=True)
    p.parse_args()
    pins=read('native/resources.json')
    refs=read('sources.json')['references']
    base='https://raw.githubusercontent.com/'
    for k,m in read('pilot/design/sources.json').items():
        for file,h in m['files'].items():
            download(base+m['repo']+'/'+m['commit']+'/'+file,dst/'src'/k/file,h,True)
    for name,h in pins.items():
        if name.startswith('src/'):
            _,k,tail=name.split('/',2)
            m=refs[k]
            download(base+m['repository']+'/'+m['sha']+'/'+tail,dst/name,h)
        elif name.startswith('model/'):
            url='https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano/resolve/d99838e261282b5198596c33d7a106ca66230ff0/'
            download(url+name.split('/')[1],dst/name,h)
    archive=dst/'waza.zip'
    download('https://github.com/microsoft/waza/releases/download/azd-ext-microsoft-azd-waza_0.42.9/microsoft-azd-waza-windows-amd64.zip',
        archive,'cc488e2385a1723e57f324966701731ccd876c092d0fc9cb5316acaa46373127')
    exe=dst/'waza.exe'
    if not exe.exists():
        with zipfile.ZipFile(archive) as z:
            data=z.read('microsoft-azd-waza-windows-amd64.exe')
        if hashlib.sha256(data).hexdigest()!=pins['waza.exe']:raise ValueError('bad binary')
        with exe.open('xb') as f:f.write(data)
    with exe.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==pins['waza.exe']
    print('Pinned public inputs verified')

if __name__=='__main__':main()
