# SAA-DOMAIN-SYSTEM

Independent public-domain and DNS operations control plane for Street Answer Artspace.

**Status:** early operational control-plane release. Local management API, dashboard, SQLite persistence, BIND export, and optional PowerDNS zone-sync adapter are implemented and tested. Public authoritative DNS is **not active** until SAA has a registered/delegated domain, stable public IPs, reachable servers, and registrar-side NS delegation.

## Design principles
- Open-source, self-hostable, provider-neutral control plane.
- No paid API or AI dependency.
- SQLite by default; PostgreSQL can be introduced behind the repository layer later.
- PowerDNS Authoritative is the recommended mature DNS engine; this project does not reimplement DNS.
- No public recursive resolver. DNS recursion is disabled in the supplied authoritative configuration.
- Dashboard and API are not a registrar and cannot create a registrable TLD.

## Implemented
- Password-based bootstrap admin, scrypt password hashes, signed HttpOnly session cookie (Secure configurable).
- RBAC (`admin`, `operator`, `viewer`) and CSRF token for state-changing requests.
- Persistent per-username login throttling, input validation, security headers, and audit log.
- Domain inventory, DNS zones and record create/read/update/delete APIs, and DNS TXT challenge verification through a configured recursive resolver.
- DNS record validation for A, AAAA, CNAME, MX, TXT, NS, CAA, SRV, PTR.
- Zone serial generation and authenticated BIND zone-file export.
- Optional PowerDNS API synchronization endpoint (`POST /api/domains/{id}/sync`) with safe stale-RRset cleanup limited to RRsets previously managed by SAA. Existing external RRsets are preserved. Requires a verified domain and configured PowerDNS API credentials.
- Domain/zone backup and additive restore, and health endpoint.
- Caddy reverse-proxy template with automatic HTTPS.
- Unit/API tests runnable with Python standard library.

## Not implemented / external prerequisites
- No registrar integration or domain purchase/registration.
- No ICANN/IANA TLD delegation.
- No public nameserver is provisioned by this repository.
- DNSSEC signing/key lifecycle and automated parent DS publication are not implemented.
- AXFR/IXFR + TSIG are not implemented; they remain an infrastructure and engineering stage. Actual transfer must be tested between two independently reachable authoritative servers.
- External DNS propagation, public TLS issuance, and multi-server failover cannot be validated in a local test environment.

## Requirements
Python 3.11+ (3.12 recommended). Linux recommended. Docker is optional. No card or paid service required for local development.

## Quick start (Linux / Termux)
```sh
python3 --version
cp .env.example .env
python3 - <<'PY'
import secrets
print("SAA_SESSION_SECRET=" + secrets.token_urlsafe(48))
print("SAA_BOOTSTRAP_PASSWORD=" + secrets.token_urlsafe(24))
PY
# Put generated values in .env; set SAA_BOOTSTRAP_PASSWORD before first run.
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m saa_domain
```
Open `http://127.0.0.1:8080`. For this local HTTP-only quick start, set `SAA_COOKIE_SECURE=false` in `.env` first; keep it `true` behind HTTPS. The first-run admin is created from `SAA_BOOTSTRAP_USER` and `SAA_BOOTSTRAP_PASSWORD`. Change/remove the bootstrap password after initialization.

For a no-third-party-dependency mode:
```sh
python -m saa_domain
```
The application server and tests use the Python standard library. `requirements.txt` is intentionally empty.

## Tests
```sh
python -m unittest discover -s tests -v
```

## Docker Compose
```sh
cp .env.example .env
# Set strong secrets in .env
docker compose up --build -d
docker compose logs -f app
```
The Compose profile starts the management application and an optional PowerDNS Authoritative container. The DNS container is not automatically exposed to the public internet; configure firewall, public IPs, NS delegation, and secondary server separately.

## Manual production deployment
1. Use a supported Linux host with static public IP and firewall control.
2. Install Python 3.11+, create a dedicated unprivileged service account.
3. Configure `.env` with a random session secret, strong bootstrap password, and `SAA_BIND=127.0.0.1`.
4. Run behind Caddy using `infrastructure/proxy/Caddyfile`.
5. Put authoritative DNS on dedicated public hosts, not behind the HTTP reverse proxy.
6. Configure primary/secondary authoritative DNS as documented in `docs/NAMESERVER-SETUP.md`.
7. Register a domain through a registrar/registry, set glue if required, then delegate NS at the registrar.
8. Verify externally with `dig +trace`, `dig @NS_IP SOA domain`, and DNSSEC tools after DNSSEC is enabled.

## Configuration
See `.env.example`. For local HTTP development set `SAA_COOKIE_SECURE=false`; for HTTPS production keep it `true`. Set `SAA_DNS_RESOLVERS` to comma-separated resolver IPs if system resolver discovery is unsuitable. In Docker Compose, `POWERDNS_API_URL` should use `http://powerdns:8081`; when running the app directly on the host, set it to the host-reachable PowerDNS API URL. Set `POWERDNS_API_URL`, `POWERDNS_API_KEY`, and `POWERDNS_SERVER_ID` before using the sync endpoint. `POWERDNS_NAMESERVERS` is optional; if blank, the app proposes `ns1.{domain}` and `ns2.{domain}` for each zone. Those names still require real server IPs and registrar glue/delegation before public use. Never commit `.env`, private keys, TSIG secrets, API tokens, or database files.

## Synchronization operations

PowerDNS synchronization requests are persisted in SQLite. The dashboard exposes recent jobs and an operator-triggered retry action. Failed jobs use bounded exponential retry eligibility; see [SYNC-OPERATIONS](docs/SYNC-OPERATIONS.md).

## Security
See `SECURITY.md` and `docs/SECURITY.md`. Bind the administration interface to localhost or a trusted private network; expose it only through HTTPS and strong authentication. Do not expose the PowerDNS API publicly.

## API quick reference
All routes except `/api/health` and `/api/login` require a session. State-changing requests require `X-CSRF-Token` from `/api/me`.

- `POST /api/login` — create a session; eight failed attempts in 15 minutes trigger a 15-minute account lockout.
- `GET /api/domains` / `POST /api/domains` — list/create domains.
- `GET /api/domains/{id}` — domain, zone, and records.
- `POST /api/domains/{id}/verify` — query `_saa-verify` TXT through a configured recursive resolver and verify the stored challenge.
- `POST /api/domains/{id}/records` — create a record.
- `PUT /api/records/{id}` / `DELETE /api/records/{id}` — update/delete a record.
- `GET /api/domains/{id}/export` — download a BIND zone file.
- `POST /api/domains/{id}/sync` — synchronize a verified zone to PowerDNS.
- `GET /api/audit` — recent audit events.

## Roadmap
See `ROADMAP.md`. Feature status is also available from `GET /api/health`.


## SAA Universal Domain Platform (Cloud Router — 0.1.0)

The Cloudflare Worker implementation in `cloudflare/worker/` adds a provider-backed routing layer to the existing DNS control plane. It is designed for a free delegated parent namespace: SAA registers project hostnames under that parent and maps each hostname to an HTTPS deployment origin. A project can move hosting providers by updating its upstream while keeping its public hostname unchanged.

Example (illustrative only; requires an actually delegated parent domain):

- `suck.<SAA_PARENT_DOMAIN>` → `https://suck-movements-record.vercel.app`
- `ifj.<SAA_PARENT_DOMAIN>` → `https://ifj-community.pages.dev`

### Cloud Router capabilities
- Cloudflare Worker HTTP reverse proxy for registered project hostnames.
- D1 registry for hostname → HTTPS upstream mappings.
- Authenticated API to list, create/update, and delete hostname mappings.
- Browser console at `/console` for bootstrap and project hostname management.
- One-time bootstrap API creates the shared wildcard DNS record and Worker route; project subdomains need no individual DNS records.
- One-time bootstrap API creates the shared wildcard DNS record and wildcard Worker route; project subdomains need no individual DNS records.
- Strict descendant-of-parent hostname validation; HTTP, credential-bearing, local and common private-IP upstreams are rejected.
- Audit log for hostname changes.
- Health endpoint at `/healthz`.

### Deploying the router
1. Obtain a free parent namespace and complete its delegation to a DNS provider you control. Do not use a placeholder or an unapproved domain.
2. Create a Cloudflare account and a D1 database named `saa-domain-registry`.
3. Replace the D1 `database_id` in `cloudflare/worker/wrangler.toml`; set `SAA_PARENT_DOMAIN` to the real delegated parent.
4. From `cloudflare/worker`, run `npm install`, apply D1 migrations, and set the `SAA_ADMIN_TOKEN` and restricted `CF_API_TOKEN` secrets (DNS Edit + Workers Routes Read/Write).
5. Run `npm test`, then `npx wrangler deploy`.
6. Open `/console` and initialize wildcard routing with the admin token.
7. Register project routes with the console or `POST /v1/hostnames`; all project subdomains use the shared wildcard route.

Example request:
```sh
curl -X POST "https://<router-host>/v1/hostnames" \\
  -H "Authorization: Bearer $SAA_ADMIN_TOKEN" \\
  -H "Content-Type: application/json" \\
  -d '{"hostname":"suck.<parent>","upstream":"https://suck-movements-record.vercel.app"}'
```

The Worker and D1 are the routing/control-plane runtime; the existing Python application remains the standalone DNS inventory and PowerDNS management implementation. No public domain, wildcard certificate, registrar authority, or deployment is claimed active by this source change. The free-plan limits and current provider account eligibility must be checked at deployment time.
