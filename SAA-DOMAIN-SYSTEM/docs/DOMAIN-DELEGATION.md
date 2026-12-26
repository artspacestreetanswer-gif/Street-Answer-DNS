# Public domain and delegation

A domain name must be registered through an accredited registrar/registry or obtained through a legitimate free-domain/subdomain programme. This software cannot mint a globally recognized TLD.

Separate concepts:
- **Ownership/registration:** legal/administrative control of the registered name.
- **DNS authority:** which nameservers publish the zone.
- **Delegation:** parent-zone NS (and glue where required) pointing to those nameservers.
- **Hosting/routing:** where HTTP applications actually run.

Activation sequence:
1. Obtain a domain/subdomain and document provider terms and renewal rules.
2. Deploy two authoritative nameservers on distinct reachable public IPs.
3. Create identical zones and validate SOA/NS.
4. Configure glue at the registrar for in-bailiwick nameservers.
5. Set parent-side NS delegation.
6. Query `dig +trace DOMAIN NS`, `dig @NS1_IP DOMAIN SOA +norecurse`, and repeat against NS2.
7. Only then mark the domain publicly delegated.

Free subdomain services often retain control of the parent zone and may impose restrictions; they are not equivalent to owning a registrable domain.
