"""Synthetic scenarios. These hand-defined references are kept apart from the runners."""
import itertools

def ledger_cases():
    # Exact units are derived from a base order quantity, not from either implementation.
    for index,n in enumerate([1, 2, 7, 12, 26, 30, 76, 100]):
        def event(e, receipt, u=n, vendor="A", line=1):
            return {"id":e, "units":u, "supplier":vendor, "receipt":receipt, "line":line}
        f=event('send-1','doc-1')
        stable=event('leg-1',None)
        for tag,scope,events,truth in [
            ('basic','stable',[stable],n),
            ('duplicate','stable',[stable,stable],n),
            ('two-orders','stable',[stable,event('leg-2',None)],2*n),
            ('inconsistent','stable',[stable,event('leg-1',None,n+1)],'HOLD'),
            ('same-doc','attempt',[f,event('send-2','doc-1')],n),
            ('separate','attempt',[f,event('send-2','doc-2')],2*n),
            ('supplier','attempt',[f,event('send-2','doc-1',vendor='B')],2*n),
            ('two-lines','attempt',[f,event('send-2','doc-1',line=2)],2*n),
            ('contradiction','attempt',[f,event('send-2','doc-1',n+1)],'HOLD'),
            ('no-evidence','attempt',[f,event('send-2',None)],'HOLD'),
            ('return-replayed','attempt',[f,event('send-2','return',-1),event('send-3','return',-1)],n-1),
        ]:
            # Emitter is registered once for the batch, never taken from an individual event.
            if index%2: events=events[::-1]
            yield f"SQL-{index+1:02}-{tag}",scope,{"id_scope":scope,"events":events},str(truth)

def voice_cases():
    # All messages are text. Human-authored truth specifies what the speaker actually meant.
    def q(text): return {"type":"prompt","last":True,"voicePrompt":text}
    def yes(n=None):
        a=q('yes')
        if n is not None: a['reply_to']=n
        return a
    cut={"type":"interrupt"}
    new=q('new shipment')
    same=q('same boxes')
    batches=[
        ('new','linked',[new,yes(1)],'NEW'),
        ('same','linked',[same,yes(1)],'SAME'),
        ('correct','linked',[new,cut,same,yes(2)],'SAME'),
        ('twice','linked',[same,yes(1),yes(1)],'SAME'),
        ('cut','linked',[same,cut,yes(1)],'HOLD'),
        ('silence','linked',[new,cut,same],'HOLD'),
        ('unsolicited','linked',[yes(1)],'HOLD'),
        ('old1','linked',[new,cut,same,yes(1)],'HOLD'),
        ('old2','linked',[same,cut,new,yes(1)],'HOLD'),
        ('after','linked',[new,cut,same,yes(1),cut],'HOLD'),
        ('future','linked',[same,yes(2)],'HOLD'),
        ('fresh','linked',[same,cut,new,yes(1),yes(2)],'NEW'),
        ('legacy','unlinked',[same,yes()],'SAME'),
        ('legacy2','unlinked',[new,yes()],'NEW'),
        ('unknown','unlinked',[new,cut,same,yes()],'HOLD'),
        ('unlinked-confirm','unlinked',[new,cut,same,yes()],'SAME'),
    ]
    for name,g,events,y in batches:
        yield 'CALL-'+name,g,{"events":events},y

def all_cases():
    return itertools.chain(ledger_cases(),voice_cases())
