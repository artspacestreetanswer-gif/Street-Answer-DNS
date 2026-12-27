# SAA Cloud Domain Router

A Cloudflare Worker reverse proxy with a D1 hostname registry. Each project receives a stable hostname while its HTTPS upstream can change independently.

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
- Secret `CF_API_TOKEN`: restricted token with Zone DNS Edit and Workers Routes Edit for this zone.

## One-time bootstrap
Deploy the Worker to `workers.dev`, apply the D1 migrations, configure the variables and secrets, then call the authenticated endpoint:
```sh
curl -X POST "https://<router-host>/v1/bootstrap" \
  -H "Authorization: Bearer $SAA_ADMIN_TOKEN"
```
Bootstrap installs one wildcard Worker route (`*.<parent>/*`) and one proxied wildcard CNAME (`*.<parent>` → router `workers.dev`). It creates the Worker route before publishing wildcard DNS. Existing wildcard records/routes owned by another service are never overwritten. Run it again safely after configuration changes.

## Project hostname API
All management endpoints require `Authorization: Bearer <SAA_ADMIN_TOKEN>`.
- `GET /v1/hostnames`
- `POST /v1/hostnames` JSON: `{"hostname":"suck.example.org","upstream":"https://origin.vercel.app"}`
- `DELETE /v1/hostnames/<hostname>`
- `POST /v1/bootstrap` one-time wildcard setup
- `GET /healthz`

Project creation only writes the hostname → upstream mapping in D1. It does not create an individual DNS record: the shared wildcard record and route cover all project subdomains. Deleting a project mapping does not remove shared wildcard DNS.

## Deployment sequence
1. Obtain a genuinely delegated parent namespace and add it as an active zone in Cloudflare.
2. Create D1 database `saa-domain-registry`; set its ID in `wrangler.toml`.
3. Deploy the Worker once: `npm install && npx wrangler deploy`.
4. Set `SAA_PARENT_DOMAIN`, `SAA_ROUTER_TARGET`, and `CF_ZONE_ID`; add secrets `SAA_ADMIN_TOKEN` and `CF_API_TOKEN`.
5. Apply migrations: `npx wrangler d1 migrations apply saa-domain-registry --remote`.
6. Deploy again, then call `POST /v1/bootstrap`.
7. Provision a project hostname with `POST /v1/hostnames`, then test from an independent network.

This project does not register public domains or obtain parent delegation. A public hostname is not ready until the parent zone is delegated, the Worker route and wildcard DNS exist, and TLS/routing are externally verified. WebSocket proxy behavior and complex origin-specific redirect/cookie rewriting are not guaranteed.
