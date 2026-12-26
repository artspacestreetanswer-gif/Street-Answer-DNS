# Authoritative DNS deployment

Use PowerDNS Authoritative, not Recursor, for public authoritative service. Keep the API bound to loopback/private networking. Permit inbound UDP/TCP 53 only. Deny unnecessary outbound and administrative access. Never configure an open recursive resolver.

Production requires at least two independently reachable authoritative nameservers, ideally separate hosts and networks. Example names: `ns1.example.org` and `ns2.example.org`; do not publish these as working SAA nameservers until addresses and service are live.

The control-plane record store is not automatically synchronized into PowerDNS in this release. The PowerDNS API adapter is provided for integration; production synchronization must be explicitly configured and tested before use. Export BIND zone files from the database before migration.
