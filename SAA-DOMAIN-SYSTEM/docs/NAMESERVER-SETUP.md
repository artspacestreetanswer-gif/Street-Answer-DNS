# Primary / secondary nameserver setup

Minimum viable public authority:
- Two continuously available Linux hosts with stable public IPs.
- Separate failure domains/networks strongly preferred.
- UDP and TCP port 53 reachable on both.
- Firewall denies all recursion and exposes no DNS management API publicly.
- Matching zone content and monitored SOA serials.

PowerDNS primary/secondary:
1. Install a current supported PowerDNS Authoritative release on both hosts.
2. Configure primary zone as Master and secondary as Slave.
3. Restrict `allow-axfr-ips` to the secondary public IP.
4. Configure TSIG key material securely on both systems and associate it with the transfer/notify policy using the syntax supported by the installed PowerDNS version.
5. Restrict NOTIFY and transfer paths by firewall.
6. Test AXFR using `dig @PRIMARY DOMAIN AXFR -y hmac-sha256:KEYNAME:BASE64SECRET` from an authorized host. Never put secrets in shell history; use protected config files.
7. Confirm secondary SOA serial follows primary. Test primary outage and recovery.

Do not assume two IPs on one machine constitute independent redundancy. Do not publish NS glue before both servers answer authoritatively.
