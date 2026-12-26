"""B variants only. No access to undisclosed reference outputs."""
from statistics import median
import json

def receipt_adapter(payload, raw):
    if payload["id_scope"]=="stable":
        return raw(payload)
    if payload["id_scope"]!="attempt":
        return 'HOLD'
    transformed=[]
    for row in payload["events"]:
        keys=[row.get(k) for k in ("supplier","receipt","line")]
        if any(x is None or x=="" for x in keys):
            return "HOLD"
        transformed.append(dict(id=json.dumps(keys,ensure_ascii=True), units=row["units"]))
    return raw(dict(events=transformed))

def adjustment(history, config):
    """History contains only matured base forecast errors, sorted by disclosure time."""
    length=config['window']
    if len(history)<length:
        return 0.,0.
    chunk=history[-length:]
    reference=median(chunk)
    limit=config['clip']
    shift=max(-limit,min(limit,reference))
    early,late=median(chunk[:length//2]),median(chunk[length//2:])
    consistent=early*late>0 and min(abs(early),abs(late))>=config['threshold']
    return shift,shift if consistent else 0.
