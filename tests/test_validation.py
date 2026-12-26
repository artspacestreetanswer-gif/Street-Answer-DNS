import unittest
from saa_domain.validation import domain_name, record_name, validate_record
class ValidationTests(unittest.TestCase):
 def test_domain(self): self.assertEqual(domain_name('Example.ORG.'),'example.org')
 def test_reject_invalid_domain(self):
  with self.assertRaises(ValueError): domain_name('localhost')
 def test_record_owner(self): self.assertEqual(record_name('@','example.org'),'example.org')
 def test_a_record(self): self.assertEqual(validate_record('A','192.0.2.1',300)[0],'A')
 def test_bad_ipv4(self):
  with self.assertRaises(ValueError): validate_record('A','999.1.1.1',300)
 def test_ttl(self):
  with self.assertRaises(ValueError): validate_record('TXT','hello',5)
 def test_cname(self):
  result=validate_record('CNAME','www.example.org',3600)
  self.assertEqual(result[0],'CNAME'); self.assertEqual(result[1],'www.example.org.')
 def test_mx_normalizes_target(self):
  self.assertEqual(validate_record('MX','10 mail.example.org',3600)[1],'10 mail.example.org.')
 def test_srv_rejects_overflow(self):
  with self.assertRaises(ValueError): validate_record('SRV','65536 0 443 target.example.org',3600)
if __name__=='__main__': unittest.main()
