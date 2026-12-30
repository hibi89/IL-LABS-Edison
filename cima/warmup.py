"""Optional local-only preload. No test inputs, redirects or downloads."""
import json,urllib.request
import model

def preload():
    if not any(x['name']==model.NAME and not x.get('remote_host') and not x.get('remote_model')
               for x in model.request('tags')['models']):
        raise ValueError('local model not found')
    payload=dict(model=model.NAME,stream=False,options=dict(num_ctx=2048,num_thread=3))
    req=urllib.request.Request(model.ROOT+'generate',json.dumps(payload).encode(),{'Content-Type':'application/json'})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect).open(req,timeout=300) as f:
        if json.load(f).get('done_reason')!='load':raise ValueError('preload not confirmed')
    print('Local model loaded')
if __name__=='__main__':preload()
