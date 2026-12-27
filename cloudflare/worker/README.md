# SAA Cloud Domain Router

This Worker is the HTTP data plane for stable SAA project hostnames. It does not register a public domain or create DNS delegations. It accepts requests for hostnames beneath `SAA_PARENT_DOMAIN`, looks up the configured HTTPS origin in D1, and proxies the request.

## Local tests

```sh
node --test
```

## Required bindings and secrets

- D1 binding: `DB`
- Variable: `SAA_PARENT_DOMAIN` — real delegated parent namespace, no wildcard prefix.
- Secret: `SAA_ADMIN_TOKEN` — random value with at least 32 characters.

## API

All management endpoints require `Authorization: Bearer <SAA_ADMIN_TOKEN>`.

- `GET /v1/hostnames`
- `POST /v1/hostnames` with JSON `{"hostname":"suck.example.org","upstream":"https://origin.vercel.app"}`
- `DELETE /v1/hostnames/<hostname>`
- `GET /healthz` (public health check)

The hostname must be a strict subdomain of the configured parent. Upstreams must be HTTPS. Never place the admin token in browser code or commit it to Git.

## Wildcard routing

After deployment, attach a wildcard DNS record and Worker route for `*.<parent>/*`. Configure the apex separately if needed. The exact DNS target and route setup depend on the selected parent-domain DNS provider. Test the route externally before using it for production traffic.

## Important limits

The first release is a minimal reverse proxy and hostname registry. It does not yet provide user accounts, project-scoped API keys, custom origin health checks, websocket proxy guarantees, automatic DNS record provisioning, registrar integration, DNSSEC, or multi-region failover. Redirects from upstreams are passed through as-is. Use trusted origins only.
