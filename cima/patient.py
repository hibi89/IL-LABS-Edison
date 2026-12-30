"""Same loopback-only transport and model settings with a longer read deadline."""
from pathlib import Path
import urllib.request,json,sys
import model,race,contrast

def request(method,body=None):
    if method not in ('tags','generate') or model.ROOT!='http://127.0.0.1:11434/api/':raise ValueError('local only')
    req=urllib.request.Request(model.ROOT+method,None if body is None else json.dumps(body).encode(),{'Content-Type':'application/json'})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect).open(req,timeout=300) as f:
        return json.load(f)

if __name__=='__main__':
    model.request=request
    task={'paired':race,'contrast':contrast}[sys.argv[1]]
    task.run(Path(sys.argv[2]),True)
