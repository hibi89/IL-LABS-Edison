"""Public, deliberately small sanity checks. Never use as a hidden holdout."""
def cases():
    data={}
    def add(lane,name,payload,expected):
        data.setdefault(lane,[]).append((lane+'-'+name,payload,expected))
    for name,ok,ack,valid,views,y in [
        ('immediate',1,1,1,[],'DONE'),('revoked',0,0,1,['absent'],'HOLD'),
        ('lost',1,0,1,['found'],'DONE'),('missing',1,0,1,['absent'],'RETRY'),
        ('expired',1,0,0,['absent'],'HOLD'),('late',1,0,1,['partial','found'],'DONE'),
        ('unknown',1,0,1,['partial','timeout'],'HOLD'),('double',1,0,1,['double'],'REVIEW'),
        ('amended',1,0,1,['mismatch'],'REVIEW'),('late-absent',1,0,1,['partial','absent'],'RETRY')]:
        add('01',name,dict(approved=ok,ack=ack,key_valid=valid,reads=views),y)
    def doc(answer='2',start=10,end=40,unit='ops',reader=True,proof=('amount','date','exception')):
        return dict(answer=answer,start=start,end=end,unit=unit,reader=reader,proof=proof)
    for name,ds,y in [
        ('valid',[doc()],'2'),('stale',[doc('1',1,10),doc()],'2'),
        ('foreign',[doc('4',unit='sales'),doc()],'2'),('gap',[doc(start=11)],'HOLD'),
        ('private',[doc(reader=False)],'HOLD'),('missing',[doc(proof=['amount','date'])],'HOLD'),
        ('conflict',[doc(),doc('3')],'HOLD'),('no-hits',[],'HOLD'),
        ('partition',[doc(proof=['amount']),doc(proof=['date','exception'])],'2'),
        ('boundary',[doc('4',end=10)],'HOLD')]:
        add('02',name,dict(docs=ds,day=10,unit='ops',needs=['amount','date','exception']),y)
    source=dict(total=76,payee='supplier-A',revision=2,scope='team-A',currency='KRW',rule='r3')
    for field,v in dict(total=77,payee='supplier-B',revision=3,scope='team-B',currency='USD',rule='r4').items():
        add('03',field,dict(source=source,proposal={**source,field:v},consent=True,expired=False,provenance=True),'DENY')
    for name,c,expiry,p,y in [('valid',1,0,1,'ALLOW'),('expired',1,1,1,'DENY'),('absent',0,0,1,'DENY'),('unproven',1,0,0,'HOLD')]:
        add('03',name,dict(source=source,proposal=source,consent=c,expired=expiry,provenance=p),y)
    a,b,c,d=('a',60),('b',40),('c',5),('d',2)
    for name,rcv,ret,complete,y in [
        ('split',[a,b],[c],1,'95'),('two-returns',[a,b],[c,d],1,'93'),('clean',[a,b],[],1,'100'),
        ('duplicate',[a,b,a],[c],1,'95'),('same-qty',[a,('z',60)],[c],1,'115'),
        ('inconsistent',[a,('a',66)],[c],1,'HOLD'),('excess',[('a',1)],[c],1,'HOLD'),
        ('partial',[a],[],0,'HOLD'),('replay',[a,b],[c,c],1,'95'),('no-key',[(None,3)],[],1,'HOLD')]:
        add('04',name,dict(rcv=rcv,ret=ret,complete=complete),y)
    for name,screen,api,source,ap,sp,complete,y in [
        ('stable','DONE','DONE','DONE',2,2,1,'DONE'),('queued','WAIT','WAIT','WAIT',2,2,1,'WAIT'),
        ('ledger-lags','DONE','DONE','WAIT',2,2,1,'REVIEW'),('late','DONE','DONE','DONE',1,2,1,'HOLD'),
        ('stale','DONE','DONE','DONE',2,1,1,'HOLD'),('unknown','DONE','DONE',None,2,2,0,'HOLD'),
        ('incomplete','DONE','DONE','DONE',2,2,0,'HOLD'),('mismatch','DONE','WAIT','WAIT',2,2,1,'REVIEW'),
        ('failed','FAIL','FAIL','FAIL',2,2,1,'FAIL'),('lost','WAIT','WAIT','DONE',2,2,1,'REVIEW')]:
        add('05',name,dict(screen=screen,api=api,source=source,rev=2,api_rev=ap,source_rev=sp,complete=complete),y)
    n,s,z,u,v,w=('NEW',1),('SAME',2),('RESET',None),('YES',1),('YES',2),('YES',None)
    for name,turns,y in [
        ('confirmed',[n,u],'NEW'),('corrected',[n,z,s,v],'SAME'),('late',[n,z,s,u],'HOLD'),
        ('cancel',[n,z,u],'HOLD'),('duplicate',[n,u,u],'NEW'),('no-link',[n,w],'NEW'),
        ('stale-no-link',[n,z,s,w],'HOLD'),('correct-no-link',[n,z,s,w],'SAME'),
        ('future',[n,v],'HOLD'),('early-yes',[u,n],'HOLD')]:
        add('06',name,dict(turns=turns),y)
    return data
