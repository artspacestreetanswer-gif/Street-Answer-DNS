import unittest
from saa_domain.security import password_hash,password_verify,sign,unsign
class SecurityTests(unittest.TestCase):
 def test_password(self):
  h=password_hash('long test password')
  self.assertTrue(password_verify('long test password',h))
  self.assertFalse(password_verify('wrong',h))
 def test_signed_token(self):
  t=sign('opaque-token','x'*40)
  self.assertEqual(unsign(t,'x'*40),'opaque-token')
  self.assertIsNone(unsign(t,'y'*40))
 def test_signed_token_signature_containing_separator(self):
  for i in range(200):
   value=f'opaque-token-{i}'
   token=sign(value,'z'*48)
   self.assertEqual(unsign(token,'z'*48),value)
if __name__=='__main__': unittest.main()
