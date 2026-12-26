import urllib.request as u,urllib.parse as p,json,secrets,os
os.umask(0o077)
url='http://127.0.0.1:18127/'
def post(path,data,token=''):
 r=u.Request(url+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json',**({'Authorization':'Bearer '+token} if token else {})})
 return json.load(u.urlopen(r))
code=post('api/onboarding/users',dict(name='Demo',username='demo',password=secrets.token_urlsafe(24),client_id=url,language='en'))['auth_code']
t=json.load(u.urlopen(url+'auth/token',p.urlencode(dict(client_id=url,code=code,grant_type='authorization_code')).encode()))
json.dump(t,open('/tmp/wtpha/token-demo','w'))
for k in ['core_config','analytics','integration']:
 post('api/onboarding/'+k,dict(client_id=url,redirect_uri=url) if k=='integration' else {},t['access_token'])
 print(k)
