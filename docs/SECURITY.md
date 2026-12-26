# Security controls

- Use HTTPS for all remote administration; keep app bound to loopback behind Caddy.
- Use a unique 32+ character random session secret and strong bootstrap password.
- Passwords use scrypt; session tokens are stored as SHA-256 hashes and signed cookies are HttpOnly/SameSite=Strict and Secure by default; disable Secure only for local HTTP development. The signature parser splits only at the token/signature boundary, not inside binary signature bytes.
- State-changing browser requests require CSRF token.
- Failed login attempts are throttled persistently per username: eight failures within a 15-minute window trigger a 15-minute lockout. This is account-level throttling, not a distributed per-IP limiter.
- RBAC: admin can restore; operator can manage domain/records; viewer is read-only.
- Enforce additional per-IP and edge rate limiting at the reverse proxy/firewall in production; the application lockout is per username and is not a substitute for network-level controls.
- Do not expose PowerDNS API or database.
- DNS rebinding: never bind the admin app to an untrusted public interface without HTTPS, authentication, host allowlisting, and proxy controls.
- Keep secrets outside repository and backups encrypted.
- Audit records do not store passwords or session tokens.
