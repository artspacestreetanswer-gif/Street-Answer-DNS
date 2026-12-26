# Architecture

```text
Operator browser
   | HTTPS (Caddy)
   v
SAA management API (Python stdlib HTTP server)
   | SQLite: users, sessions, domains, zones, records, audit
   | BIND export / PowerDNS adapter
   v
PowerDNS Authoritative (separate DNS host recommended)
   | UDP/TCP 53
Public DNS clients

Independent secondary authoritative host <--- AXFR/IXFR + TSIG ---> Primary
```

The management plane and public DNS data plane are separated. The web control plane must not become a recursive resolver. A future release should add an explicit transactional publisher from zone database to PowerDNS and test rollback semantics.
