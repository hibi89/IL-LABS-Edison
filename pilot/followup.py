"""Second batch: run only after observing the pooled-correction failure in batch 1.
Make a disposable copy of this lab with an independent seed plan. No product changes.
"""
import argparse,shutil,subprocess,sys
from tempfile import TemporaryDirectory
from pathlib import Path
from common import ROOT

def main():
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('destination',type=Path)
    args=p.parse_args()
    with TemporaryDirectory() as d:
        folder=Path(d)
        for name in ['cases.py','capture.py','policies.py','common.py','voice.mjs']:
            shutil.copyfile(ROOT/name,folder/name)
        (folder/'design').mkdir()
        shutil.copyfile(ROOT/'design/sources.json',folder/'design/sources.json')
        shutil.copyfile(ROOT/'design/plan2.json',folder/'design/plan.json')
        subprocess.run([sys.executable,'-B',str(folder/'capture.py'),str(args.source.resolve()),str(args.destination.resolve())],
                       check=True,cwd=folder)
if __name__=='__main__':main()
