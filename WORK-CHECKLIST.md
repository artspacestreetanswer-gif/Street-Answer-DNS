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


## Milestone 0.4.0 — Cloud routing foundation

### Completed in source
- [x] Add Cloudflare Worker universal HTTP router.
- [x] Add D1 hostname registry and audit schema.
- [x] Add authenticated hostname registry API (list, upsert, delete).
- [x] Enforce configured parent-domain boundary for public hostnames.
- [x] Require HTTPS deployment origins and reject common private/local targets.
- [x] Add Node.js validation tests.
- [x] Add deployment and operational documentation.
- [x] Update CI to run the Worker test suite.

### Not yet verified / external actions
- [ ] Create Cloudflare account resources and D1 database.
- [ ] Set real delegated parent domain and secret values in deployment environment.
- [ ] Deploy Worker and apply remote D1 migration.
- [ ] Configure wildcard DNS + Worker route.
- [ ] Verify TLS, DNS propagation, and proxy behavior from an independent network.
- [ ] Connect actual SAA project deployments and confirm hostname stability after changing an upstream.

### Next engineering actions
1. Add end-to-end Worker tests with a D1-compatible test harness.
2. Add ownership challenge and per-project access controls.
3. Add hostname status/disable and safe upstream update workflow.
4. Integrate the existing Python DNS control plane with the cloud hostname registry without duplicating source-of-truth data.

## Milestone 0.5.0 — managed DNS provisioning

### Completed in source
- [x] Cloudflare DNS API integration for proxied CNAME provisioning.
- [x] SAA ownership marker on managed records.
- [x] Conflict protection: never overwrite a pre-existing unmanaged DNS record.
- [x] Safe deletion limited to SAA-managed DNS records.
- [x] Store DNS record ID with hostname registry entry.
- [x] Mocked tests for create, conflict, and delete flows.
- [x] Document required zone ID, router target, and restricted DNS API token.
- [x] Update roadmap and checklist.

### Remaining verification
- [ ] Test against a real disposable Cloudflare zone and confirm CNAME target/proxy behavior.
- [ ] Deploy Worker + D1 on an authorized account.
- [ ] Acquire/delegate free parent namespace and verify authoritative DNS.
- [ ] Verify HTTPS certificate issuance and request routing externally.
- [ ] Add abuse controls: per-IP rate limits, project credentials, hostname verification, and operation quotas.

### Next action
Add ownership verification and abuse controls before exposing hostname registration beyond the trusted SAA administrator.
## Milestone 0.6.0 — wildcard bootstrap and router hardening

### Completed in source
- [x] Use one shared wildcard DNS record for all SAA project subdomains.
- [x] Add API bootstrap to create the wildcard Worker route and DNS record.
- [x] Create route first, then publish wildcard DNS.
- [x] Protect pre-existing wildcard DNS records and Worker routes.
- [x] Project registration now writes only hostname-to-upstream mapping in D1.
- [x] Project deletion leaves shared wildcard DNS intact.
- [x] Reject IP literals and local/internal upstream names.
- [x] Remove untrusted forwarding headers and set trusted proxy headers.
- [x] Preserve upstream base path.
- [x] Add mocked tests for bootstrap and conflict cases.
- [x] Update deployment docs, roadmap, and checklist.

### External verification still required
- [ ] Use a real delegated parent zone and scoped Cloudflare API token.
- [ ] Apply D1 migrations and deploy Worker.
- [ ] Call `POST /v1/bootstrap` and verify API success.
- [ ] Confirm wildcard DNS resolution and Worker route match from independent networks.
- [ ] Confirm HTTPS certificate and route to at least one real SAA project.
- [ ] Test origin redirects, cookies, large uploads, and non-GET requests.
- [ ] Add origin ownership challenge, API rate limits, and admin token rotation.

### Next action
Run the first live bootstrap after SAA has an authorized Cloudflare zone, token, D1 database, and delegated parent domain. Do not label the public platform operational before independent DNS/TLS checks pass.
## Milestone 0.7.0 — browser console and API abuse control

### Completed in source
- [x] Add browser console for bootstrap and project hostname management.
- [x] Admin token remains in memory only; no localStorage/sessionStorage.
- [x] Apply CSP, no-store, anti-framing, and referrer protections.
- [x] Add per-IP D1-backed limit of 60 API requests per minute.
- [x] Add D1 migration for rate-limit counters.
- [x] Add console and health endpoint tests.
- [x] Update README, roadmap, and checklist.

### External verification still required
- [ ] Deploy Worker and D1 to an authorized Cloudflare account.
- [ ] Verify browser console on the deployed HTTPS endpoint.
- [ ] Verify rate limiting with real requests.
- [ ] Verify wildcard DNS, Worker routing, TLS, and upstream behavior from an independent network.
- [ ] Add origin ownership verification and token rotation/revocation.

### Next action
Run a live deployment only after the delegated parent domain and Cloudflare account resources are available. No public domain or live service is claimed active before those checks.

## Milestone 0.8.0 — stable-origin redirect behavior

### Completed in source
- [x] Rewrite same-origin upstream redirects back to the stable SAA hostname.
- [x] Set forwarded protocol from the actual incoming request.
- [x] Test same-origin redirect rewriting.
- [x] Test that caller-supplied forwarding headers are discarded.
- [x] Update Worker documentation, roadmap, and checklist.

### Remaining external verification
- [ ] Test real redirects and cookie behavior against SAA project origins.
- [ ] Verify full login/session flows on projects moved behind SAA hostnames.
- [ ] Complete live DNS/TLS/Worker checks after zone credentials are available.

## Milestone 0.8.1 — control-plane isolation

### Completed in source
- [x] Console, health, and admin API are only available on router workers.dev hostname.
- [x] Project hostnames proxy root and all non-control paths to registered upstreams.
- [x] Add tests for project root routing and admin API isolation.
- [x] Correct root README duplicate capability line.
- [x] Update roadmap and checklist.

### Remaining external verification
- [ ] Verify project homepage and app routes against a real origin.
- [ ] Verify admin console only on the router workers.dev endpoint after deployment.
- [ ] Complete live wildcard DNS/TLS tests after account and delegated zone setup.

## Milestone 0.8.2 — CI regression test corrections

### Completed
- [x] Correct Worker health version expectation.
- [x] Correct isolated project-route test expectation when D1 is intentionally absent.
- [x] Update roadmap and checklist.

### Remaining
- [ ] Confirm all CI jobs pass on the new main commit.
- [ ] Live deployment and DNS/TLS verification remain blocked on external account/domain prerequisites.
