# Security Policy

Report vulnerabilities privately to the repository maintainers. Do not publish working exploit details before a fix is available.

Supported baseline: Python 3.11+. Keep the host OS and Python patched. Rotate session/API secrets after suspected compromise. Back up the database encrypted and store backups off-host.

The management API must not be exposed directly to the public internet. Use HTTPS, a firewall, and an unprivileged service account. PowerDNS API must remain on loopback/private networking. Do not enable recursion on authoritative servers.

See `docs/SECURITY.md` for deployment controls.
