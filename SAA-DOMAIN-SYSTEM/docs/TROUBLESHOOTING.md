# Troubleshooting

- Startup refuses to run: set `SAA_SESSION_SECRET` to 32+ characters and a bootstrap password of 14+ characters.
- Login fails: check `SAA_BOOTSTRAP_USER`; bootstrap account is created only on an empty users table.
- 403 CSRF: reload the dashboard and authenticate again; do not disable CSRF in production.
- Record rejected: check type-specific content syntax and TTL range.
- Zone is not public: confirm parent delegation, glue, port 53 UDP/TCP, and authoritative SOA response from both nameservers.
- TLS not issued: the domain must resolve to the Caddy host and inbound TCP 80/443 must be reachable.
- AXFR fails: check TSIG name/algorithm/secret, primary allowlist, secondary source IP, TCP 53, and zone transfer policy.
