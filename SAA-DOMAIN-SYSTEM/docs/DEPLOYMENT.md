# Deployment

## Local
See README Quick start. Local mode is suitable for development and internal testing only.

## Docker Compose
Compose runs the app and an optional PowerDNS Authoritative container. It intentionally binds the management port to localhost. DNS ports are not published by default. Review PowerDNS image/version and config before production.

## Manual Linux
Create a dedicated service account, install source under `/opt/SAA-DOMAIN-SYSTEM`, set an environment file readable only by the service account, create `/var/lib/saa-domain`, install the systemd unit, and place Caddy in front. Run DNS on separate hosts.

## Free infrastructure reality
The application can be built and tested at zero cost. Public always-on DNS needs stable reachable IPs and uptime. Free compute tiers may sleep, change IPs, block port 53, or prohibit authoritative DNS; verify provider terms and network behavior before using them. A free HTTP app host is not automatically a valid nameserver host.
