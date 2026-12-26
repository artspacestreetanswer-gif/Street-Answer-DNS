# PowerDNS synchronization

The application stores domain and record intent in SQLite. PowerDNS Authoritative is the DNS serving engine; the application does not implement authoritative DNS itself.

## Configuration

Set these values in the application environment:

- `POWERDNS_API_URL` — private API URL reachable from the application container.
- `POWERDNS_API_KEY` — PowerDNS API key; never expose it to browsers or public networks.
- `POWERDNS_SERVER_ID` — normally `localhost` for the bundled single server.
- `POWERDNS_NAMESERVERS` — comma-separated NS hostnames used when creating a zone, e.g. `ns1.example.org,ns2.example.org`.

The PowerDNS API should bind only to a private interface/network. Do not publish port 8081 to the internet.

## Synchronize a zone

1. Create a domain in the SAA dashboard/API.
2. Publish the displayed `_saa-verify` TXT challenge.
3. Call the verification endpoint; it queries the TXT record through a configured recursive resolver. For production, independently confirm the result and parent delegation.
4. Add the desired records.
5. Call `POST /api/domains/{id}/sync` with an authenticated session and CSRF token.

The sync adapter creates a missing PowerDNS zone, replaces RRsets represented in SQLite, and removes stale RRsets only when they were previously recorded as SAA-managed. Existing external RRsets are preserved. The application persists its managed RRset keys after successful synchronization. The SOA and default apex NS records are preserved. The endpoint reports a failure if the PowerDNS API cannot be reached. A durable retry queue and persisted sync status are not implemented yet.

## Safety notes

- Do not use this control plane as proof that a domain is delegated or publicly reachable.
- Do not expose the PowerDNS API key.
- A successful API sync only proves that PowerDNS accepted the API requests; it does not prove external DNS propagation.
- Test against a disposable PowerDNS instance before operating production zones.
