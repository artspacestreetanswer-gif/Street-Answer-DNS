# Roadmap and release checklist

## Completed in 0.3.0 (local software scope)
- [x] Persist PowerDNS synchronization jobs, status, attempt count, result, and failure detail.
- [x] Exponential retry scheduling metadata (30 seconds up to one hour).
- [x] Authenticated endpoint to inspect recent synchronization history.
- [x] Authenticated endpoint to retry eligible failed synchronizations.
- [x] Dashboard view for sync history and retry action.
- [x] Regression test for failed sync persistence and successful retry.


## Completed in 0.2.0 (local software scope)
- [x] SQLite persistence and bootstrap initialization
- [x] Scrypt password hashes, signed HttpOnly sessions, RBAC, CSRF protection
- [x] Domain inventory and recursive-resolver TXT challenge verification
- [x] DNS record create/read/update/delete API with input validation
- [x] CNAME coexistence checks and monotonic zone serial updates
- [x] BIND zone-file export endpoint
- [x] PowerDNS API adapter with create-if-missing, RRset replacement, and stale-RRset cleanup
- [x] Explicit authenticated PowerDNS sync endpoint; domain must be marked verified first
- [x] Persist managed RRset ownership and only delete stale RRsets previously managed by SAA
- [x] Send fully qualified RRset names and quote TXT RDATA for PowerDNS
- [x] Audit events for record changes and DNS synchronization
- [x] Dashboard, health endpoint, backup/restore, deployment templates
- [x] DNS TXT challenge verification through configured/system recursive resolvers
- [x] DNS target normalization and SQLite thread-safety lock
- [x] Signed-session parser hardening with regression tests
- [x] Unit/API tests and source compilation checks

## Remaining engineering work
- [x] Add persistent per-username login throttling
- [ ] Add administrator/user management APIs and edge per-IP rate limiting
- [ ] Add zone export/import validation and safe serial/TTL policy tests
- [ ] Add PowerDNS integration tests against a real disposable authoritative instance
- [x] Add persisted last-sync status and a manual retry queue so failed syncs are visible/recoverable
- [ ] Add configurable apex SOA/NS policy and validate generated zone files with `named-checkzone`
- [ ] Implement DNSSEC signing/key lifecycle and parent DS workflow
- [ ] Implement TSIG-protected AXFR/IXFR and secondary nameserver operations

## External infrastructure prerequisites
- [ ] Deploy primary authoritative DNS on a public Linux host with static public IPv4/IPv6
- [ ] Deploy secondary authoritative DNS on a separately routed host/provider/network
- [ ] Configure firewall for authoritative DNS TCP/UDP 53; keep PowerDNS API private
- [ ] Register/obtain a public domain and configure registrar NS delegation/glue
- [ ] Verify authoritative answers and propagation from independent networks/resolvers
- [ ] Enable DNSSEC and publish DS at the parent registry after signing is verified
- [ ] Configure TLS termination and external uptime monitoring for the management dashboard

## Release rule
Never mark public DNS, domain ownership, TLS, DNSSEC, redundancy, or propagation complete based only on local tests. The `verify` API queries `_saa-verify` through a recursive resolver. This is a resolver-based ownership check, not proof of parent-zone delegation or global propagation; validate independently before production.


## Completed in 0.4.0 (cloud routing foundation)
- [x] Add Cloudflare Worker reverse-proxy runtime for project hostnames.
- [x] Add D1 schema for hostname registry and routing audit log.
- [x] Add authenticated hostname list/upsert/delete API.
- [x] Validate that provisioned hostnames are strict descendants of the configured parent namespace.
- [x] Require HTTPS upstreams and reject credentials and common local/private targets.
- [x] Add unit tests for hostname and upstream validation.
- [x] Document deployment prerequisites and provider setup.
- [ ] Verify Worker + D1 deployment on a real free account and test external wildcard routing.
- [ ] Add integration tests against a disposable D1 database and live upstream fixture.
- [ ] Add route ownership verification, rate limiting, per-project credentials, and hostname lifecycle controls.

## Updated platform direction
SAA Domain is evolving from a DNS inventory into a domain platform: a stable project hostname is mapped to a changeable HTTPS deployment origin. The parent namespace must be genuinely registered/delegated; software cannot mint public TLDs or claim unowned domains. The Worker router is a cloud data-plane component, while the existing Python service remains available as a self-hosted DNS management control plane.

## Completed in 0.5.0 source — managed DNS provisioning
- [x] Create/update proxied CNAME records through the Cloudflare DNS API during hostname provisioning.
- [x] Mark SAA-managed records and refuse to overwrite records not owned by SAA.
- [x] Delete only DNS records carrying the SAA ownership marker.
- [x] Persist Cloudflare DNS record IDs in D1.
- [x] Add mocked API tests for record creation, conflict protection, and safe deletion.
- [ ] Verify DNS API operations against a real disposable Cloudflare zone.
- [ ] Add rate limiting, hostname ownership challenge, and per-project credentials.
- [ ] Verify end-to-end routing and TLS using an actually delegated parent domain.
## Completed in 0.6.0 source — wildcard router bootstrap and routing hardening
- [x] Replace per-project DNS records with one shared proxied wildcard CNAME.
- [x] Add authenticated bootstrap endpoint to install wildcard Worker route and wildcard DNS.
- [x] Create Worker route before publishing wildcard DNS.
- [x] Refuse to overwrite wildcard DNS or Worker routes owned by another service.
- [x] Keep project hostname create/delete operations in D1; retain shared wildcard DNS when a project is removed.
- [x] Reject IP-literal and local/internal upstream hostnames.
- [x] Strip caller-supplied forwarding headers before setting trusted proxy headers.
- [x] Preserve configured upstream base paths.
- [x] Add mocked tests for wildcard DNS, Worker route, conflicts, bootstrap ordering, and upstream validation.
- [ ] Verify bootstrap against a real Cloudflare zone and account token.
- [ ] Verify DNS, Worker route matching, TLS, and origin behavior from an independent network.
- [ ] Add origin ownership challenge, API rate limits, and admin token rotation.
## Completed in 0.7.0 source — browser console and API abuse control
- [x] Add same-origin browser console for bootstrap, hostname create/update, list, and delete.
- [x] Keep admin token in page memory only; do not persist it to browser storage.
- [x] Add restrictive CSP, no-store, frame denial, and no-referrer headers to console.
- [x] Add D1-backed per-source-IP API rate limit (60 requests per minute) using keyed IP digests.
- [x] Add migration for API rate-limit storage.
- [x] Add console and health endpoint tests.
- [ ] Verify console and rate limiter on a live Worker + D1 deployment.
- [ ] Add origin ownership verification and credential rotation/revocation workflow.

## Completed in 0.8.0 source — stable-origin redirect behavior
- [x] Rewrite same-origin upstream redirects to the stable public SAA hostname.
- [x] Preserve incoming request protocol in trusted `X-Forwarded-Proto`.
- [x] Add regression tests for redirect rewriting and spoofed forwarding headers.
- [ ] Verify redirects against real Vercel/Pages deployments and test cookie-domain behavior.

## Completed in 0.8.1 source — control-plane isolation
- [x] Restrict console, health, and management API to the router's own workers.dev hostname.
- [x] Route every project hostname path, including root and `/v1/*`, to its registered upstream.
- [x] Add regression tests preventing the console from hijacking project homepages or exposing management endpoints.
- [x] Remove duplicated capability entry in the root README.

## Completed in 0.8.2 source — regression test corrections
- [x] Align health endpoint version assertion with Worker release version.
- [x] Assert the expected unavailable-registry response when a project route is tested without D1.
- [x] Keep CI regression coverage for control-plane isolation.
