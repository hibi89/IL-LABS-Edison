"""Tiny mechanisms under test. No vendor SDKs or access to a scoring key."""
import sqlite3
from contextlib import closing

def recovery(x,arm):
    # Model what the client can see, not actual delivery, with a bounded two-read budget.
    if not x['approved']:return 'HOLD'
    if x['ack']:return 'DONE'
    if arm=='A':return 'RETRY' if x['key_valid'] else 'HOLD'
    views=x['reads'] if arm=='B' else x['reads'][:1]
    for state in views:
        if state=='found':return 'DONE'
        if state=='absent':return 'RETRY' if x['key_valid'] else 'HOLD'
        if state in ('mismatch','double'):return 'REVIEW'
    return 'HOLD'

def retrieval(x,arm):
    # Ordered rows represent a frozen shortlist. No LLM or automatic retrieval here.
    docs=[d for d in x['docs'] if d['reader']]
    if arm!='A':
        docs=[d for d in docs if d['start']<=x['day']<d['end'] and d['unit']==x['unit']]
    if not docs:return 'HOLD'
    if arm=='B' and (len({d['answer'] for d in docs})!=1 or
                     not set(x['needs'])<=set().union(*(set(d['proof']) for d in docs))):
        return 'HOLD'
    return docs[0]['answer']

def approval(x,arm):
    source,proposal=x['source'],x['proposal']
    if not x['consent']:return 'DENY'
    if any(k not in proposal for k in source):return 'HOLD'
    keys=['total'] if arm=='A' else ['total','revision','payee']
    if arm=='B':
        keys=list(source)
        if not x['provenance']:return 'HOLD'
        if x['expired']:return 'DENY'
    return 'ALLOW' if all(source[k]==proposal[k] for k in keys) else 'DENY'

def sql(x,arm):
    # Only fixed queries, bound values and a fresh in-memory database.
    with closing(sqlite3.connect(':memory:')) as con:
        for k in ('rcv','ret'):
            con.execute(f'CREATE TABLE {k}(doc TEXT, units INTEGER)')
            con.executemany(f'INSERT INTO {k} VALUES (?,?)',x[k])
        if arm=='A':
            n=con.execute('SELECT COALESCE(sum(a.units-coalesce(b.units,0)),0) FROM rcv a LEFT JOIN ret b ON 1=1').fetchone()[0]
        else:
            def total(k):
                q=f'SELECT sum(units) FROM {k}'
                if arm=='B':
                    q=f'SELECT sum(units) FROM (SELECT DISTINCT doc, units FROM {k})'
                return con.execute(q).fetchone()[0] or 0
            if arm=='B':
                if not x['complete']:return 'HOLD'
                for k in ('rcv','ret'):
                    if con.execute(f'SELECT doc FROM {k} GROUP BY doc HAVING doc IS NULL OR min(units)!=max(units)').fetchone():
                        return 'HOLD'
            n=total('rcv')-total('ret')
        return str(n) if n>=0 else 'HOLD'

def orbit(x,arm):
    if arm=='A':return x['screen']
    if x['api']!=x['screen']:return 'REVIEW'
    if arm=='S':return x['screen']
    if not x['complete'] or x['source'] is None:return 'HOLD'
    if x['api_rev']!=x['rev'] or x['source_rev']!=x['rev']:return 'HOLD'
    return x['screen'] if x['source']==x['screen'] else 'REVIEW'

def speech(x,arm):
    # Synthetic, already transcribed event stream. English session replay is separate.
    active=None
    saved=None
    for token,question in x['turns']:
        if saved:break
        if token=='RESET':active=None
        elif token in ('SAME','NEW'):active=(token,question)
        elif token=='YES' and active:
            if arm=='A' or (arm=='S' and question is None) or (question is not None and question==active[1]):
                saved=active[0]
    return saved or 'HOLD'

PROBES=dict(zip(('01','02','03','04','05','06'),(recovery,retrieval,approval,sql,orbit,speech)))
