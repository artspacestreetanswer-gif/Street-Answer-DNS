# DNS design

PowerDNS Authoritative is selected as the supported production engine. The application validates record data and maintains a local zone inventory; it exports BIND-compatible zone files. The PowerDNS API client is an integration primitive, not an assertion that records are already synchronized.

Supported record types: A, AAAA, CNAME, MX, TXT, NS, CAA, SRV, PTR. TTL range: 60–86400 seconds. CNAME coexistence is rejected for the same owner name. SOA serials advance monotonically. Review special handling for apex records and DNS class/owner syntax before large-scale migration.
