import json, urllib.request, websocket
def call(port, method, params=None):
    v=json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json/version'))
    ws=websocket.create_connection(v['webSocketDebuggerUrl'], suppress_origin=True, timeout=30)
    ws.send(json.dumps({'id':1,'method':method,'params':params or {}}))
    while True:
        r=json.loads(ws.recv())
        if r.get('id')==1: ws.close(); return r
src=call(9229,'Storage.getCookies')
cs=src.get('result',{}).get('cookies',[])
# 2026-12-14: chatgpt/openai added so the AI-image runs can sign in too
pat=('google.com','meta.ai','facebook.com','meta.com','gstatic','grok.com','x.ai','x.com','twitter.com','linkedin.com',
     'chatgpt.com','openai.com','oaiusercontent.com','oaistatic.com','googleusercontent.com','auth0.com')
keep=[c for c in cs if any(c['domain'].lstrip('.').endswith(p) for p in pat)]
print('src total',len(cs),'keep',len(keep))
def conv(c):
    d={k:c[k] for k in ('name','value','domain','path','secure','httpOnly','sameSite') if k in c}
    if c.get('expires',-1)>0: d['expires']=c['expires']
    return d
r=call(9230,'Storage.setCookies',{'cookies':[conv(c) for c in keep]})
print('set',{k:v for k,v in r.items() if k!='id'})
