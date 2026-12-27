# SAA Cloud Domain Router

A Cloudflare Worker reverse proxy with a D1 hostname registry and a lightweight browser console. Each project receives a stable hostname while its HTTPS upstream can change independently.

## Local tests
```sh
node --test
```

## Required bindings, variables, and secrets
- D1 binding: `DB`
- `SAA_PARENT_DOMAIN`: real delegated parent zone managed in the Cloudflare account.
- `SAA_ROUTER_TARGET`: this Worker's `workers.dev` hostname, without scheme.
- `CF_ZONE_ID`: ID of the parent zone.
- `CF_WORKER_SCRIPT`: optional script name; defaults to `saa-domain-router`.
- Secret `SAA_ADMIN_TOKEN`: random value of at least 32 characters.
- Secret `CF_API_TOKEN`: restricted token with Zone DNS Edit, Workers Routes Read, and Workers Routes Write for this zone.

## Console
Open `https://<router-host>/console`. The console and management API are served only on the router's own `workers.dev` hostname; project hostnames proxy every path, including `/` and `/v1/*`, to their registered upstream. Enter the admin token; it stays in page memory and is not written to browser storage. Use the console to initialize wildcard routing, register/update project hostnames, inspect mappings, and delete mappings. The token remains a privileged credential; use it only on a trusted device and HTTPS origin.

## One-time bootstrap
Deploy the Worker to `workers.dev`, apply D1 migrations, configure variables and secrets, then call `POST /v1/bootstrap` from the console or API. Bootstrap installs one wildcard Worker route (`*.<parent>/*`) and one proxied wildcard CNAME (`*.<parent>` → router `workers.dev`). It creates the Worker route before publishing wildcard DNS. Existing wildcard records/routes owned by another service are never overwritten. Run it again safely after configuration changes.

## Project hostname API
All management endpoints require `Authorization: Bearer <SAA_ADMIN_TOKEN>`.
- `GET /v1/hostnames`
- `POST /v1/hostnames` JSON: `{"hostname":"suck.example.org","upstream":"https://origin.vercel.app"}`
- `DELETE /v1/hostnames/<hostname>`
- `POST /v1/bootstrap`
- `GET /healthz`

Project creation writes the hostname → upstream mapping in D1. It does not create an individual DNS record: the shared wildcard record and route cover project subdomains. Deleting a project mapping does not remove shared wildcard DNS. Management API requests are limited to 60 per source IP per minute using a keyed IP digest stored in D1.

## Deployment sequence
1. Obtain a genuinely delegated parent namespace and add it as an active zone in Cloudflare.
2. Create D1 database `saa-domain-registry`; set its ID in `wrangler.toml`.
3. Deploy the Worker once: `npm install && npx wrangler deploy`.
4. Set `SAA_PARENT_DOMAIN`, `SAA_ROUTER_TARGET`, and `CF_ZONE_ID`; add secrets `SAA_ADMIN_TOKEN` and `CF_API_TOKEN`.
5. Apply migrations: `npx wrangler d1 migrations apply saa-domain-registry --remote`.
6. Deploy again, then open `/console` and initialize wildcard routing.
7. Register a project hostname, then test from an independent network.

This project does not register public domains or obtain parent delegation. A public hostname is not ready until the parent zone is delegated, the Worker route and wildcard DNS exist, and TLS/routing are externally verified. Same-origin HTTP redirects are rewritten back to the public SAA hostname. Cookie-domain rewriting, WebSocket proxy behavior, and complex origin-specific redirect flows are not guaranteed.
