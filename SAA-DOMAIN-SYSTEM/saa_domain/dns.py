import time, json, urllib.request, urllib.error, os, socket, struct, secrets, ipaddress
from .validation import domain_name
class PowerDNS:
    def __init__(self, url, key, server="localhost"):
        self.url=url.rstrip("/"); self.key=key; self.server=server
    def request(self, method, path, data=None):
        if not self.key: raise RuntimeError("PowerDNS API key is not configured")
        body=json.dumps(data).encode() if data is not None else None
        req=urllib.request.Request(self.url + path, data=body, method=method,
            headers={"X-API-Key":self.key,"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req, timeout=8) as r: return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e: raise RuntimeError(f"PowerDNS API returned HTTP {e.code}") from e
    def create_zone(self, name, nameservers):
        name=domain_name(name)+"."
        return self.request("POST",f"/api/v1/servers/{self.server}/zones",{"name":name,"kind":"Master","nameservers":nameservers})
    def replace_records(self, zone, rrsets):
        return self.request("PATCH",f"/api/v1/servers/{self.server}/zones/{zone}.",{"rrsets":rrsets})
    def get_zone(self, zone):
        return self.request("GET",f"/api/v1/servers/{self.server}/zones/{zone}.")
    def sync_zone(self, domain, records, nameservers, managed_rrsets=None):
        fqdn=domain_name(domain)+"."
        created=False
        try:
            self.get_zone(domain)
        except RuntimeError as exc:
            if "HTTP 404" not in str(exc):
                raise
            self.create_zone(domain, nameservers)
            created=True
        grouped={}
        for record in records:
            owner="@" if record["name"]==domain else record["name"].removesuffix("."+domain)
            key=(owner,record["type"])
            pdns_name=fqdn if owner=="@" else owner+"."+fqdn
            content=record["content"]
            if record["type"]=="TXT" and not (content.startswith('"') and content.endswith('"')):
                content='"'+content.replace('\\','\\\\').replace('"','\\"')+'"'
            grouped.setdefault(key, {"name":pdns_name,"type":record["type"],"ttl":record["ttl"],"changetype":"REPLACE","records":[]})
            grouped[key]["records"].append({"content":content,"disabled":bool(record.get("disabled",False))})
        rrsets=list(grouped.values())
        desired=set(grouped)
        deleted=0
        # Delete only RRsets previously written by this application. Never erase
        # records that existed before SAA took control of the zone.
        for old in (managed_rrsets or []):
            key=(old.get("name","@"),old.get("type",""))
            if key in desired or key==("@","NS"):
                continue
            pdns_name=fqdn if key[0]=="@" else key[0]+"."+fqdn
            rrsets.append({"name":pdns_name,"type":key[1],"changetype":"DELETE"})
            deleted+=1
        if rrsets:
            self.replace_records(domain,rrsets)
        return {"zone":fqdn,"rrsets":len(grouped),"deleted_stale_rrsets":deleted,"created":created,"synced":True,
                "managed_rrsets":[{"name":name,"type":rtype} for name,rtype in sorted(desired)]}

def _dns_skip_name(packet, offset):
    """Return the offset immediately after a DNS name, following compression safely."""
    pos=offset; jumped=False; end=None; steps=0
    while True:
        if pos>=len(packet): raise ValueError("Malformed DNS name")
        length=packet[pos]
        if length==0:
            pos+=1
            return end if jumped else pos
        if length & 0xC0 == 0xC0:
            if pos+1>=len(packet): raise ValueError("Malformed DNS compression pointer")
            pointer=((length & 0x3F)<<8)|packet[pos+1]
            if pointer>=len(packet): raise ValueError("DNS compression pointer out of range")
            if not jumped: end=pos+2
            pos=pointer; jumped=True; steps+=1
            if steps>32: raise ValueError("DNS compression pointer loop")
            continue
        if length & 0xC0: raise ValueError("Unsupported DNS label encoding")
        pos+=1+length
        if pos>len(packet): raise ValueError("Malformed DNS label")

def _dns_txt_answers(packet, query_id):
    if len(packet)<12: raise ValueError("Truncated DNS response")
    ident,flags,qd,an,ns,ar=struct.unpack("!HHHHHH",packet[:12])
    if ident!=query_id or not flags & 0x8000: raise ValueError("Mismatched DNS response")
    rcode=flags & 0x000F
    if rcode==3: return []
    if rcode!=0: raise RuntimeError(f"DNS resolver returned RCODE {rcode}")
    offset=12
    for _ in range(qd):
        offset=_dns_skip_name(packet,offset)+4
        if offset>len(packet): raise ValueError("Truncated DNS question")
    answers=[]
    for _ in range(an):
        offset=_dns_skip_name(packet,offset)
        if offset+10>len(packet): raise ValueError("Truncated DNS answer")
        rtype,rclass,ttl,rdlength=struct.unpack("!HHIH",packet[offset:offset+10]); offset+=10
        end=offset+rdlength
        if end>len(packet): raise ValueError("Truncated DNS RDATA")
        if rtype==16 and rclass==1:
            chunks=[]; pos=offset
            while pos<end:
                size=packet[pos]; pos+=1
                if pos+size>end: raise ValueError("Malformed TXT character-string")
                chunks.append(packet[pos:pos+size]); pos+=size
            answers.append(b"".join(chunks).decode("utf-8",errors="replace"))
        offset=end
    return answers

def _recv_exact(sock, size):
    chunks=[]
    while size:
        part=sock.recv(size)
        if not part: raise RuntimeError("Truncated TCP DNS response")
        chunks.append(part); size-=len(part)
    return b"".join(chunks)

def dns_txt_lookup(name, resolvers=None, timeout=2.0):
    """Resolve TXT via configured/system recursive resolvers using the stdlib DNS wire format."""
    ascii_name=name.rstrip(".").encode("idna").decode("ascii")
    if len(ascii_name)>253: raise ValueError("DNS query name is too long")
    labels=ascii_name.split(".")
    if any(not label or len(label)>63 for label in labels): raise ValueError("Invalid DNS query name")
    qname=b"".join(bytes([len(label)])+label.encode("ascii") for label in labels)+b"\0"
    if resolvers is None:
        resolvers=[x.strip() for x in os.getenv("SAA_DNS_RESOLVERS","").split(",") if x.strip()]
        if not resolvers:
            try:
                resolvers=[line.split()[1] for line in open("/etc/resolv.conf",encoding="ascii") if line.strip().startswith("nameserver ")]
            except OSError: resolvers=[]
    if not resolvers: resolvers=["1.1.1.1","8.8.8.8"]
    errors=[]
    for resolver in resolvers:
        try:
            ip=ipaddress.ip_address(resolver); family=socket.AF_INET6 if ip.version==6 else socket.AF_INET
            query_id=secrets.randbelow(65536)
            packet=struct.pack("!HHHHHH",query_id,0x0100,1,0,0,0)+qname+struct.pack("!HH",16,1)
            destination=(resolver,53) if family==socket.AF_INET else (resolver,53,0,0)
            with socket.socket(family,socket.SOCK_DGRAM) as sock:
                sock.settimeout(timeout); sock.sendto(packet,destination); response,_=sock.recvfrom(65535)
            if len(response)>=4 and struct.unpack("!H",response[2:4])[0] & 0x0200:
                with socket.create_connection((resolver,53),timeout=timeout) as sock:
                    sock.settimeout(timeout); sock.sendall(struct.pack("!H",len(packet))+packet)
                    size=struct.unpack("!H",_recv_exact(sock,2))[0]
                    response=_recv_exact(sock,size)
            return _dns_txt_answers(response,query_id)
        except Exception as exc: errors.append(f"{resolver}: {exc}")
    raise RuntimeError("Unable to query TXT record: "+"; ".join(errors))

def verify_domain_txt(domain, expected):
    values=dns_txt_lookup("_saa-verify."+domain_name(domain))
    return expected in values

def configured_powerdns():
    url=os.getenv("POWERDNS_API_URL","").strip()
    key=os.getenv("POWERDNS_API_KEY","").strip()
    if not url or not key:
        raise RuntimeError("PowerDNS is not configured; set POWERDNS_API_URL and POWERDNS_API_KEY")
    return PowerDNS(url,key,os.getenv("POWERDNS_SERVER_ID","localhost"))
def next_serial(previous):
    # Monotonic YYYYMMDDnn serial, with fallback to previous+1 for clock anomalies.
    today=int(time.strftime("%Y%m%d"))*100
    return max(today, int(previous)+1)
def bind_zone(domain, serial, records, nameservers=None):
    nameservers=nameservers or [f"ns1.{domain}.",f"ns2.{domain}."]
    lines=[f"$ORIGIN {domain}.", "$TTL 3600", f"@ IN SOA {nameservers[0]} hostmaster.{domain}. ({serial} 3600 900 1209600 300)"]
    lines.extend(f"@ IN NS {ns.rstrip('.')}." for ns in nameservers)
    for r in records:
        owner="@" if r["name"]==domain else r["name"].removesuffix("."+domain)
        typ=r["type"]; content=r["content"]
        if typ=="TXT" and not (content.startswith('"') and content.endswith('"')):
            content='"'+content.replace('\\','\\\\').replace('"','\\"')+'"'
        lines.append(f'{owner} {r["ttl"]} IN {typ} {content}')
    return "\n".join(lines)+"\n"
