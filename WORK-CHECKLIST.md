# SAA-DOMAIN-SYSTEM work checklist

## Current milestone: 0.3.0 — persistent synchronization operations

### Completed in 0.3.0
- [x] Persist synchronization jobs, status, attempts, result, error, and retry timestamp.
- [x] Expose authenticated synchronization history endpoint.
- [x] Add bounded exponential retry scheduling and manual retry endpoint.
- [x] Add dashboard synchronization history and retry control.
- [x] Add GitHub Actions CI for Python tests/compile and JavaScript syntax.
- [x] Ensure BIND export includes apex SOA and NS records.
- [x] Test failed synchronization recovery end-to-end with a mocked PowerDNS outage.

### Next release focus: real PowerDNS integration

### Completed
- [x] Add DNS record update endpoint.
- [x] Add authenticated BIND zone export endpoint.
- [x] Add explicit PowerDNS zone synchronization endpoint.
- [x] Create missing PowerDNS zones and replace desired RRsets.
- [x] Remove only SAA-managed stale RRsets; preserve pre-existing external RRsets.
- [x] Persist managed RRset ownership and send PowerDNS fully qualified owner names.
- [x] Require domain status `verified` before authoritative sync.
- [x] Add API and adapter tests for record update, export, create/sync, and stale cleanup.
- [x] Update README and roadmap to distinguish implemented features from external prerequisites.
- [x] Verify TXT challenge through configured/system recursive DNS resolvers.
- [x] Normalize DNS target names and enforce MX/SRV numeric bounds.
- [x] Serialize SQLite operations across threaded HTTP requests.
- [x] Fix signed-session parsing edge case and add 200 round-trip regression cases.
- [x] Update dashboard with verification, edit/delete, BIND export, and PowerDNS sync actions.

### Remaining
- [x] Add persisted last-sync status, retries, and failure recovery (manual retry endpoint; managed RRset ownership is persisted).
- [ ] Add real PowerDNS container integration tests.
- [x] Implement persistent per-username login throttling.
- [ ] Add administrator/user management APIs and edge per-IP rate limiting.
- [ ] Validate exported zones using an authoritative DNS parser/checker.
- [ ] Implement DNSSEC and secondary nameserver / TSIG / AXFR/IXFR.
- [ ] Complete public deployment and external propagation tests only after infrastructure exists.

### Next action
Add disposable real-PowerDNS integration tests, zone parser validation, and DNS TXT timeout/malformed-response coverage. Do not claim public DNS readiness until two external authoritative servers and registrar delegation are tested. Keep public authority disabled until external infrastructure is proven.
