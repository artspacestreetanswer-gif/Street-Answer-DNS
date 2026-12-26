# Changelog

## 0.3.0 — Persistent DNS synchronization operations
- Persist sync jobs and expose status, attempts, timestamps, results, and failure details.
- Schedule bounded exponential retry eligibility and provide an authenticated manual retry endpoint.
- Add dashboard synchronization history and retry controls.
- Add regression coverage for PowerDNS outage and recovery.
- Include apex SOA/NS records in BIND exports.
- Add GitHub Actions CI for unit/API tests and syntax checks.


## 0.2.0 — 2026-12-26
- Added DNS record update API with owner/type/content/TTL validation and zone serial bump.
- Added authenticated BIND zone-file export endpoint.
- Added explicit PowerDNS synchronization endpoint for verified domains.
- PowerDNS synchronization now creates missing zones, uses fully qualified RRset names, quotes TXT data, and removes only stale RRsets previously managed by SAA while preserving pre-existing external records, SOA, and default apex NS. Managed RRset ownership is persisted in SQLite.
- Added regression tests for API updates, exports, PowerDNS create/sync, and stale RRset cleanup.
- Added real DNS TXT challenge lookup and verification using system/configured recursive resolvers.
- Normalized DNS target names for CNAME, NS, PTR, MX, and SRV records; tightened numeric validation.
- Serialized SQLite operations across request threads.
- Fixed a probabilistic session-authentication failure caused by splitting signed tokens at the wrong separator when signature bytes contained a period; added 200 round-trip regression cases.
- Added persistent per-username login throttling with a 15-minute lockout after eight failures.
- Updated dashboard to verify TXT records, edit/delete records, export zones, and trigger PowerDNS sync.
- Corrected Docker Compose PowerDNS API addressing and project documentation.

## 0.1.0 — initial baseline
- Initial management API, dashboard, SQLite schema, security primitives, DNS validation, BIND export helper, and deployment templates.
