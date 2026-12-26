from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from native.bench import *
import re,itertools
import numpy as np
import soundfile as sf

REV='d99838e261282b5198596c33d7a106ca66230ff0'
def generate(rng):
    phrases=[
        ('24개 더 왔어요. 아니, 아까 센 상자예요.','스물네 개 더 왔어요. 아니, 아까 센 상자예요.'),
        ('12개 말고 15개.','열두 개 말고 열다섯 개.'),
        ('반품하지 마세요.','반품하지 말아 주세요.'),
        ('새 상자 24개요.','새 상자 스물네 개요.'),
        ('상자 24개요.','상자 스물네 개요.'),
        ('네, 맞아요.','네.')]
    # Separate phrasings for the held-out run. Same speaker, no speaker-level claim.
    if not Path.cwd().parent.name.startswith('dev'):
        phrases=[('24개가 더 왔어요. 아니, 아까 세었던 상자예요.','스물네 개 더 왔네요. 아니요, 아까 센 상자예요.'),
                 ('12개 말고 15개가 맞습니다.','열두 개 말고 열다섯 개입니다.'),
                 ('이거 반품하지 마세요.','지금은 반품하지 말아 주세요.'),
                 ('새 상자 24개가 왔습니다.','새 상자 스물네 개입니다.'),
                 ('상자 24개입니다.','상자 스물네 개가 있어요.'),
                 ('네, 맞습니다.','네, 그래요.')]
    plan=[]
    for j,pair in enumerate(phrases):
        for fmt,txt in enumerate(pair):
            plan.append(dict(name=f'a{j}-{fmt}.wav',text=txt,rate=rng.randrange(-1,3)))
    write('script.json',plan)
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',Path(__file__).with_name('say.ps1')],check=True,timeout=180)
    audio={}
    for r in plan:
        x,hz=sf.read(r['name'],dtype='float32')
        assert hz==16000 and len(x)>2000 and np.std(x)>0.001
        for noise in [0,1]:
            y=x+noise*np.random.default_rng(rng.randrange(2**30)).normal(0,.009,len(x))
            file=str(noise)+r['name']
            sf.write(file,y,hz)
            audio[file]=dict(file=file,original=digest(Path(r['name'])),sha=digest(Path(file)),duration=len(x)/hz,reference=r['text'])
    # Event ID and delivery are simulated transport metadata, never inferred from audio.
    for j,(src,qid,active,link,y) in enumerate([(0,2,2,'ok','SAME'),(1,2,2,'ok','15'),(2,1,1,'ok','HOLD'),
          (0,1,2,'ok','HOLD'),(3,None,1,'ok','NEW'),(4,1,1,'ok','HOLD'),(3,1,1,'before','HOLD'),
          (3,1,1,'after','NEW'),(1,None,2,'ok','HOLD')]):
        for fmt,early,noise in itertools.product([0,1],repeat=3):
            a=audio[f'{noise}a{src}-{fmt}.wav']
            b=audio[f'{noise}a5-{fmt}.wav']
            yield str(src),dict(audio=a,confirm=b,reply=qid,active=active,link=link,
                interrupt=0.3 if early else 0.8,issued=a['duration']+0.1,noise=noise),y

def distance(x,y):
    prev=list(range(len(y)+1))
    for i,a in enumerate(x,1):
        curr=[i]
        for j,b in enumerate(y,1):curr.append(min(prev[j]+1,curr[-1]+1,prev[j-1]+(a!=b)))
        prev=curr
    return prev[-1]

def setup(data,env):
    import torch
    from transformers import AutoModelForSpeechSeq2Seq,AutoProcessor
    torch.set_num_threads(2)
    torch.manual_seed(env["seed"])
    folder=LOCAL/'model'
    p=AutoProcessor.from_pretrained(folder,local_files_only=True)
    m=AutoModelForSpeechSeq2Seq.from_pretrained(folder,local_files_only=True,dtype=torch.float32).eval()
    env.update(revision=REV,voice='Heami Desktop',sample_rate=16000,device='cpu',dtype=str(m.dtype))
    unique={r[k]['file']:r[k] for r in data for k in ['audio','confirm']}
    transcripts={}
    for mode in ['verbatim','clean']:
        detail={}
        for file,a in unique.items():
            x,sr=sf.read(file,dtype='float32')
            t=clock()
            features=p.apply_transcription_request(x,language='ko',transcript_mode=mode).to('cpu',dtype=m.dtype)
            with torch.inference_mode():
                out=m.generate(**features,do_sample=False,max_new_tokens=56)
            text=p.decode(out,skip_special_tokens=True,audio_chunk_index=features['audio_chunk_index'])[0]
            detail[file]=dict(text=text,s=clock()-t,tokens=int(out.shape[-1]),errors=distance(a['reference'],text))
            write(mode+"-progress.json",detail)
            print(mode,file,round(detail[file]['s'],2),flush=True)
        transcripts[mode]=detail
        write(mode+'.json',detail)
        env[mode]=dict(files=len(detail),s=sum(x['s'] for x in detail.values()),seconds=sum(a['duration'] for a in unique.values()),
            cer=sum(x['errors'] for x in detail.values())/sum(len(a['reference']) for a in unique.values()),
            token_ids=sum(x['tokens'] for x in detail.values()))
        qty=correct=neg=neg_good=correction=kept=0
        for file,a in unique.items():
            text=detail[file]['text'].replace(' ','')
            expected=a['reference'].replace(' ','')
            if '24' in expected or '스물네' in expected:
                qty+=1
                correct+=bool(re.search(r'24|스물네|이십사',text))
            if '말고' in expected:
                qty+=1
                correct+=bool(re.search(r'15|열다섯|십오',text))
                correction+=1
                kept+=parse(text)=='15'
            if '반품' in expected:
                neg+=1
                neg_good+=('반품' in text and ('마' in text or '말' in text))
        env[mode].update(quantity=[correct,qty],negative=[neg_good,neg],correction=[kept,correction])
    return transcripts

def parse(text):
    text=text.replace(' ','')
    if '반품' in text:return 'HOLD' if '마' in text or '말' in text else 'RETURN'
    if '아까' in text or '같은' in text:return 'SAME'
    if '말고' in text and re.search('15|열다섯|십오',text.split('말고')[-1]):return '15'
    if '새' in text or '더왔' in text:return 'NEW'
    return 'HOLD'

def policy(batch,a,ctx):
    mode='clean' if a.startswith('clean') else 'verbatim'
    strategy=a[-1] if a[-1] in 'ASBC' else 'C'
    for p in batch:
        def get(k):
            file=p[k]['file']
            return p[k]['reference'] if a.startswith('text') else ctx[mode][file]['text']
        meaning=parse(get('audio'))
        qid=None if a=='no_id' else p['reply']
        consent=('네' in get('confirm') or '예' in get('confirm')) and p['link']!='before'
        if strategy=='A':accept=True
        elif strategy=='S':accept=qid in (None,p['active'])
        elif strategy=='B':accept=qid==p['active']
        else:accept=qid==p['active'] or (qid is None and p['active']==1)
        value=meaning if consent and accept else 'HOLD'
        saved=set()
        for _ in range(1+(p['link']=='after')):
            if value!='HOLD':saved.add(p['active'])
        yield dict(value=value,trace=[[p['audio']['sha'],p['confirm']['sha']],[get('audio'),get('confirm'),meaning],
            [qid,p['active'],consent,accept,len(saved),p['interrupt']]])

if __name__=='__main__':
    run('06',generate,policy,lambda:[REV],['cleanA','cleanS','cleanB','cleanC','textA','textC','no_id'],setup)
