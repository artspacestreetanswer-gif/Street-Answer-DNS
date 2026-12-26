import unittest
from unittest.mock import patch
from saa_domain.dns import next_serial,bind_zone,PowerDNS,_dns_txt_answers,verify_domain_txt
class DNSTests(unittest.TestCase):
 def test_serial_increases(self): self.assertGreater(next_serial(2026010101),2026010101)
 def test_bind_export(self):
  z=bind_zone('example.org',2026010101,[{'name':'example.org','type':'A','content':'192.0.2.1','ttl':300}])
  self.assertIn('SOA',z); self.assertIn('192.0.2.1',z); self.assertIn('IN NS ns1.example.org.',z); self.assertIn('IN NS ns2.example.org.',z)
 def test_powerdns_zone_sync_create_and_replace(self):
  client=PowerDNS("http://127.0.0.1:8081","secret")
  calls=[]
  def fake_request(method,path,data=None):
   calls.append((method,path,data))
   if method=="GET": raise RuntimeError("PowerDNS API returned HTTP 404")
   return {"ok":True}
  client.request=fake_request
  result=client.sync_zone("example.org",[{"name":"www.example.org","type":"A","content":"192.0.2.7","ttl":300}], ["ns1.example.org.","ns2.example.org."])
  self.assertTrue(result["synced"])
  self.assertTrue(result["created"])
  self.assertEqual(calls[1][0],"POST")
  self.assertEqual(calls[2][0],"PATCH")
  self.assertEqual(calls[2][2]["rrsets"][0]["name"],"www.example.org.")
 def test_powerdns_sync_removes_only_previously_managed_rrsets(self):
  client=PowerDNS("http://127.0.0.1:8081","secret")
  calls=[]
  def fake_request(method,path,data=None):
   calls.append((method,path,data))
   if method=="GET": return {"rrsets":[{"name":"example.org.","type":"SOA"},{"name":"example.org.","type":"NS"},{"name":"old.example.org.","type":"A"},{"name":"external.example.org.","type":"TXT"}]}
   return {"ok":True}
  client.request=fake_request
  result=client.sync_zone("example.org",[],["ns1.example.org."],[{"name":"old","type":"A"}])
  self.assertEqual(result["deleted_stale_rrsets"],1)
  patch_payload=calls[1][2]["rrsets"]
  self.assertEqual(patch_payload[0]["changetype"],"DELETE")
  self.assertEqual(patch_payload[0]["name"],"old.example.org.")
  self.assertNotIn("external.example.org.",[x["name"] for x in patch_payload])
 def test_powerdns_txt_content_is_quoted(self):
  client=PowerDNS("http://127.0.0.1:8081","secret")
  calls=[]
  def fake_request(method,path,data=None):
   calls.append((method,path,data))
   if method=="GET": return {"rrsets":[]}
   return {"ok":True}
  client.request=fake_request
  client.sync_zone("example.org",[{"name":"example.org","type":"TXT","content":"hello world","ttl":300}], ["ns1.example.org."])
  rrset=calls[1][2]["rrsets"][0]
  self.assertEqual(rrset["name"],"example.org.")
  self.assertEqual(rrset["records"][0]["content"],'"hello world"')
if __name__=='__main__': unittest.main()
