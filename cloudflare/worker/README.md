# SAA Cloud Domain Router

HTTP routing and DNS provisioning data plane for stable SAA project hostnames.

## Local tests
```sh
node --test
```

## Required bindings, variables, and secrets
- D1 binding: `DB`
- `SAA_PARENT_DOMAIN`: real delegated parent namespace.
- `SAA_ROUTER_TARGET`: router's `workers.dev` hostname, without scheme.
- Secret `SAA_ADMIN_TOKEN`: random value of at least 32 characters.
- Secret `CF_API_TOKEN`: Cloudflare API token scoped to DNS Edit for the target zone.
- `CF_ZONE_ID`: ID of the parent zone.

## DNS provisioning
When a hostname is registered, the Worker creates or updates a proxied CNAME pointing to `SAA_ROUTER_TARGET`. The DNS record is tagged with `managed-by:saa-domain-router`. Existing records without this marker are never overwritten. Deletion removes only a record carrying the SAA ownership marker. The parent zone must already be active in the Cloudflare account and the Worker must be deployed before provisioning project hostnames.

## API
All management endpoints require `Authorization: Bearer <SAA_ADMIN_TOKEN>`.
- `GET /v1/hostnames`
- `POST /v1/hostnames` JSON: `{"hostname":"suck.example.org","upstream":"https://origin.vercel.app"}`
- `DELETE /v1/hostnames/<hostname>`
- `GET /healthz`

Hostnames must be strict descendants of `SAA_PARENT_DOMAIN`; upstreams must use HTTPS. Never put tokens in browser code or commit them to Git. Cloudflare token should be restricted to the parent zone and DNS Edit permission.

## Deployment sequence
1. Obtain and delegate a free parent namespace to a Cloudflare zone controlled by SAA.
2. Create D1 database `saa-domain-registry` and set its ID in `wrangler.toml`.
3. Deploy the Worker once to obtain its `workers.dev` hostname.
4. Set `SAA_PARENT_DOMAIN` and `SAA_ROUTER_TARGET` in `wrangler.toml`.
5. Set `CF_ZONE_ID` as a variable and add secrets `SAA_ADMIN_TOKEN` and `CF_API_TOKEN`.
6. Apply migrations: `npx wrangler d1 migrations apply saa-domain-registry --remote`.
7. Deploy again and verify `/healthz`.
8. Provision a project hostname through the API. Test DNS resolution and TLS externally.

This release does not register public domains, obtain parent delegation, provide registrar integration, implement DNSSEC, or guarantee WebSocket proxy support. Do not announce a hostname until external DNS and TLS checks pass.
