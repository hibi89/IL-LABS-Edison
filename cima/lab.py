"""Offline replay. Each experiment has immutable checkpoints and derived exports."""
import argparse,json,os,tempfile,webbrowser
from pathlib import Path
import archive,cycle,view
from engine import digest
HOME=Path(__file__).resolve().parent

def source():
    return digest({f:(HOME/f).read_text(encoding='utf8') for f in
        ('cycle.py','engine.py','archive.py','model.py','trial.py','fresh.py','evidence.py','lab.py','view.py')})

def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8')

def publish(file,data,check=False):
    if not check and not file.exists():
        fd,name=tempfile.mkstemp(dir=file.parent)
        try:
            with os.fdopen(fd,'wb') as stream:
                stream.write(data);stream.flush();os.fsync(stream.fileno())
            try:
                if os.name=='nt':os.rename(name,file)
                else:os.link(name,file)
            except FileExistsError:pass
        finally:Path(name).unlink(missing_ok=True)
    if not file.is_file() or file.read_bytes()!=data:raise ValueError('missing or mismatched file '+str(file))

def execute(root,seed=2413,n=512,budget=8,model_dir=None,action='run'):
    if action not in ('run','freeze','verify'):raise ValueError('action')
    verify=action=='verify'
    models=archive.read(model_dir)
    plan=dict(version='1.1',seed=seed,n=n,budget=budget,source=source(),models=digest(models))
    folder=root/digest(plan)[:20]
    if not verify:folder.mkdir(parents=True,exist_ok=True)
    frozen=cycle.freeze(seed,n,budget)
    publish(folder/'plan.json',encode(dict(plan=plan,frozen=frozen)),verify)
    if action=='freeze':return folder
    report=dict(plan=plan,frozen=frozen,answers=cycle.evaluate(frozen),models=models)
    publish(folder/'evidence.json',encode(report),verify)
    page=view.render(json.loads(encode(report)),digest(report)).encode('utf8')
    publish(folder/'report.html',page,verify)
    publish(folder/'receipt.json',encode(dict(evidence=digest(report),html=digest(page.decode()))),verify)
    return folder/'report.html'

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['run','freeze','verify'])
    parser.add_argument('--root',type=Path,default=HOME/'runs')
    parser.add_argument('--model-dir',type=Path)
    parser.add_argument('--seed',type=int,default=2413)
    parser.add_argument('--cases',type=int,default=512)
    parser.add_argument('--budget',type=int,default=8)
    parser.add_argument('--open',action='store_true')
    a=parser.parse_args()
    path=execute(a.root,a.seed,a.cases,a.budget,a.model_dir,a.action)
    print(a.action,'OK',path)
    if a.open and a.action=='run':webbrowser.open(path.resolve().as_uri())
if __name__=='__main__':main()
