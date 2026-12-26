import os, tempfile, threading, urllib.request, urllib.error, json, unittest
from http.server import ThreadingHTTPServer
from saa_domain import server
class APITests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory()
  os.environ.update({'SAA_DATABASE':cls.tmp.name+'/test.db','SAA_SESSION_SECRET':'s'*48,'SAA_BOOTSTRAP_PASSWORD':'test-password-strong-123','SAA_BOOTSTRAP_USER':'tester'})
  server.APP=server.App()
  cls.http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
  cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
  cls.base='http://127.0.0.1:'+str(cls.http.server_port)
 @classmethod
 def tearDownClass(cls):
  cls.http.shutdown();cls.tmp.cleanup()
 def req(self,path,method='GET',data=None,headers=None):
  body=json.dumps(data).encode() if data is not None else None
  req=urllib.request.Request(self.base+path,data=body,method=method,headers=headers or {})
  try:
   with urllib.request.urlopen(req) as r:
    raw=r.read(); value=raw.decode() if not r.headers.get('Content-Type','').startswith('application/json') else json.loads(raw)
    return r.status,value,r.headers
  except urllib.error.HTTPError as e:
   raw=e.read()
   try:value=json.loads(raw)
   except Exception:value=raw.decode(errors='replace')
   return e.code,value,e.headers
 def test_login_and_create_domain(self):
  status,d,h=self.req('/api/login','POST',{'username':'tester','password':'test-password-strong-123'},{'Content-Type':'application/json'})
  self.assertEqual(status,200)
  cookie=h['Set-Cookie'].split(';')[0]
  status,me,_=self.req('/api/me',headers={'Cookie':cookie})
  self.assertEqual(status,200)
  status,created,_=self.req('/api/domains','POST',{'name':'example.org'},{'Cookie':cookie,'X-CSRF-Token':d['csrf'],'Content-Type':'application/json'})
  self.assertEqual(status,201);self.assertEqual(created['name'],'example.org')
 def test_health_is_public(self):
  status,d,_=self.req('/api/health');self.assertEqual(status,200);self.assertFalse(d['public_authority_active'])

 def test_record_update_api(self):
  status,login,h=self.req('/api/login','POST',{'username':'tester','password':'test-password-strong-123'},{'Content-Type':'application/json'})
  cookie=h['Set-Cookie'].split(';')[0]
  headers={'Cookie':cookie,'X-CSRF-Token':login['csrf'],'Content-Type':'application/json'}
  status,created,_=self.req('/api/domains','POST',{'name':'update-test.example.org'},headers)
  self.assertEqual(status,201)
  did=created['id']
  status,record,_=self.req(f'/api/domains/{did}/records','POST',{'name':'www','type':'A','content':'192.0.2.10'},headers)
  self.assertEqual(status,201)
  status,updated,_=self.req(f'/api/records/{record["id"]}','PUT',{'name':'www','type':'A','content':'192.0.2.11','ttl':600},headers)
  self.assertEqual(status,200)
  status,detail,_=self.req(f'/api/domains/{did}',headers={'Cookie':cookie})
  self.assertEqual(status,200)
  self.assertEqual(detail['records'][0]['content'],'192.0.2.11')
  self.assertEqual(detail['records'][0]['ttl'],600)


 def test_zone_export_endpoint(self):
  status,login,h=self.req('/api/login','POST',{'username':'tester','password':'test-password-strong-123'},{'Content-Type':'application/json'})
  cookie=h['Set-Cookie'].split(';')[0]
  headers={'Cookie':cookie,'X-CSRF-Token':login['csrf'],'Content-Type':'application/json'}
  status,created,_=self.req('/api/domains','POST',{'name':'export-test.example.org'},headers)
  self.assertEqual(status,201)
  self.req(f'/api/domains/{created["id"]}/records','POST',{'name':'@','type':'A','content':'192.0.2.22'},headers)
  status,body,hdr=self.req(f'/api/domains/{created["id"]}/export',headers={'Cookie':cookie})
  self.assertEqual(status,200)
  self.assertIn('192.0.2.22',body)
  self.assertIn('text/dns',hdr['Content-Type'])


 def test_domain_verification_uses_dns_lookup(self):
  from unittest.mock import patch
  status,login,h=self.req('/api/login','POST',{'username':'tester','password':'test-password-strong-123'},{'Content-Type':'application/json'})
  cookie=h['Set-Cookie'].split(';')[0]
  headers={'Cookie':cookie,'X-CSRF-Token':login['csrf'],'Content-Type':'application/json'}
  status,created,_=self.req('/api/domains','POST',{'name':'verify-test.example.org'},headers)
  self.assertEqual(status,201)
  with patch('saa_domain.server.verify_domain_txt',return_value=True):
   status,result,_=self.req(f'/api/domains/{created["id"]}/verify','POST',{},headers)
  self.assertEqual(status,200)
  self.assertEqual(result['status'],'verified')


 def test_sync_endpoint_persists_managed_rrsets(self):
  from unittest.mock import patch
  status,login,h=self.req('/api/login','POST',{'username':'tester','password':'test-password-strong-123'},{'Content-Type':'application/json'})
  cookie=h['Set-Cookie'].split(';')[0]
  headers={'Cookie':cookie,'X-CSRF-Token':login['csrf'],'Content-Type':'application/json'}
  status,created,_=self.req('/api/domains','POST',{'name':'sync-test.example.org'},headers)
  self.assertEqual(status,201)
  did=created['id']
  self.req(f'/api/domains/{did}/records','POST',{'name':'www','type':'A','content':'192.0.2.33'},headers)
  with patch('saa_domain.server.verify_domain_txt',return_value=True):
   status,_,_=self.req(f'/api/domains/{did}/verify','POST',{},headers)
  self.assertEqual(status,200)
  class FakePowerDNS:
   def sync_zone(self,domain,records,nameservers,managed):
    self.assertion=(domain,len(records),len(managed))
    return {'zone':domain+'.','rrsets':1,'deleted_stale_rrsets':0,'created':True,'synced':True,'managed_rrsets':[{'name':'www','type':'A'}]}
  fake=FakePowerDNS()
  with patch('saa_domain.server.configured_powerdns',return_value=fake):
   status,result,_=self.req(f'/api/domains/{did}/sync','POST',{},headers)
  self.assertEqual(status,200)
  self.assertEqual(fake.assertion,("sync-test.example.org",1,0))
  z=server.APP.db.one('SELECT id FROM zones WHERE domain_id=?',(did,))
  managed=server.APP.db.all('SELECT name,type FROM managed_rrsets WHERE zone_id=?',(z['id'],))
  self.assertEqual([(x['name'],x['type']) for x in managed],[('www','A')])


 def test_failed_sync_is_persisted_and_retryable(self):
  from unittest.mock import patch
  status,login,h=self.req('/api/login','POST',{'username':'tester','password':'test-password-strong-123'},{'Content-Type':'application/json'})
  cookie=h['Set-Cookie'].split(';')[0]
  headers={'Cookie':cookie,'X-CSRF-Token':login['csrf'],'Content-Type':'application/json'}
  status,created,_=self.req('/api/domains','POST',{'name':'retry-test.example.org'},headers)
  did=created['id']
  with patch('saa_domain.server.verify_domain_txt',return_value=True):
   status,_,_=self.req(f'/api/domains/{did}/verify','POST',{},headers)
  self.assertEqual(status,200)
  class Broken:
   def sync_zone(self,*args): raise RuntimeError('temporary PowerDNS outage')
  with patch('saa_domain.server.configured_powerdns',return_value=Broken()):
   status,result,_=self.req(f'/api/domains/{did}/sync','POST',{},headers)
  self.assertEqual(status,502)
  self.assertEqual(result['retry_after'],30)
  jobs_status,jobs,_=self.req('/api/sync-jobs',headers={'Cookie':cookie})
  self.assertEqual(jobs_status,200)
  job=next(x for x in jobs['jobs'] if x['id']==result['job_id'])
  self.assertEqual(job['status'],'failed')
  server.APP.db.execute('UPDATE sync_jobs SET next_retry_at=0 WHERE id=?',(result['job_id'],))
  class Healthy:
   def sync_zone(self,*args): return {'zone':'retry-test.example.org.','rrsets':0,'deleted_stale_rrsets':0,'created':True,'synced':True,'managed_rrsets':[]}
  with patch('saa_domain.server.configured_powerdns',return_value=Healthy()):
   retry_status,retry,_=self.req('/api/sync-jobs/retry','POST',{},headers)
  self.assertEqual(retry_status,200)
  self.assertEqual(retry['retried'],1)
  final=server.APP.db.one('SELECT status,attempts FROM sync_jobs WHERE id=?',(result['job_id'],))
  self.assertEqual(final['status'],'succeeded')
  self.assertEqual(final['attempts'],2)

 def test_login_throttle_persists_and_blocks(self):
  for _ in range(7):
   status,_,_=self.req('/api/login','POST',{'username':'throttle-user','password':'wrong'},{'Content-Type':'application/json'})
   self.assertEqual(status,401)
  status,result,_=self.req('/api/login','POST',{'username':'throttle-user','password':'wrong'},{'Content-Type':'application/json'})
  self.assertEqual(status,429)
  self.assertGreater(result['retry_after'],0)
  server.APP.db.execute('DELETE FROM login_throttle WHERE username=?',('throttle-user',))

if __name__=='__main__':unittest.main()
