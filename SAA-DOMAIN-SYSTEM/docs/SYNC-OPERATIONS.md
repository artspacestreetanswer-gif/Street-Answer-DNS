# DNS synchronization operations

The management API persists every PowerDNS synchronization request in `sync_jobs`.
A job moves through `pending`, `succeeded`, or `failed`; attempts, timestamps,
result JSON, and bounded error details are retained in SQLite.

## API

- `GET /api/sync-jobs` — authenticated history, newest 100 jobs.
- `POST /api/domains/{id}/sync` — start a synchronization for a verified domain.
- `POST /api/sync-jobs/retry` — retry eligible failed jobs. Requires an authenticated
  admin or operator session and CSRF token. The endpoint processes at most 20 jobs.

Failed jobs become eligible after exponential backoff starting at 30 seconds and
capped at one hour. Retry is intentionally operator-triggered; this release does
not run a background worker. A successful retry reconciles the current database
state, not a stale snapshot from the original request.

The application only deletes stale RRsets previously recorded in
`managed_rrsets`. Existing RRsets not previously managed by SAA are preserved.

## Operational caution

A successful API sync confirms that PowerDNS accepted the zone update. It does not
prove registrar delegation, public reachability, DNSSEC validity, or propagation.
Validate the zone on the authoritative server and query it from an independent
network before production use.
