import ipaddress, re
DOMAIN_RE = re.compile(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$", re.I)
def domain_name(value):
    value = value.strip().rstrip(".").lower()
    if not DOMAIN_RE.fullmatch(value): raise ValueError("Invalid fully-qualified public domain name")
    return value
def record_name(value, zone):
    value = value.strip().rstrip(".").lower()
    if value == "@": return zone
    if value == zone or value.endswith("." + zone): return value
    if not re.fullmatch(r"[a-z0-9_*-]+(?:\.[a-z0-9_*-]+)*", value): raise ValueError("Invalid record owner name")
    return value + "." + zone
def validate_record(rtype, content, ttl, priority=0):
    t = rtype.upper()
    if t not in {"A","AAAA","CNAME","MX","TXT","NS","CAA","SRV","PTR"}: raise ValueError("Unsupported record type")
    if not 60 <= int(ttl) <= 86400: raise ValueError("TTL must be between 60 and 86400 seconds")
    c = content.strip()
    if not c or len(c) > 2048: raise ValueError("Record content is required and must be <= 2048 chars")
    if t == "A": ipaddress.IPv4Address(c)
    elif t == "AAAA": ipaddress.IPv6Address(c)
    elif t in {"CNAME","NS","PTR"}:
        c=domain_name(c)+"."
    elif t == "MX":
        p = c.split()
        if len(p) != 2 or not p[0].isdigit(): raise ValueError("MX content must be '<priority> <hostname>'")
        priority_value=int(p[0])
        if not 0<=priority_value<=65535: raise ValueError("MX priority must be between 0 and 65535")
        c=f"{priority_value} {domain_name(p[1])}."
    elif t == "CAA":
        if not re.fullmatch(r'\d+\s+(issue|issuewild|iodef)\s+".+"', c): raise ValueError('CAA content must be: flags issue "ca.example"')
    elif t == "SRV":
        p=c.split()
        if len(p)!=4 or not all(x.isdigit() for x in p[:3]): raise ValueError("SRV content must be priority weight port target")
        nums=[int(x) for x in p[:3]]
        if any(x>65535 for x in nums): raise ValueError("SRV priority, weight, and port must be <= 65535")
        c=f"{nums[0]} {nums[1]} {nums[2]} {domain_name(p[3])}."
    elif t == "TXT" and len(c.encode()) > 4096: raise ValueError("TXT record too long")
    return t, c, int(ttl), int(priority)
