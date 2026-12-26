import os, json, time, secrets, html, urllib.parse, mimetypes
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from pathlib import Path
from .db import Database
from .security import password_hash, password_verify, sign, unsign, token_hash
from .validation import domain_name, record_name, validate_record
from .dns import next_serial, bind_zone, configured_powerdns, verify_domain_txt

BASE=Path(__file__).resolve().parent.parent
class App:
    def __init__(self):
        self.db=Database(os.getenv("SAA_DATABASE","./data/saa-domain.sqlite3"))
        self.secret=os.getenv("SAA_SESSION_SECRET","")
        if len(self.secret)<32: raise RuntimeError("SAA_SESSION_SECRET must be at least 32 characters")
        self.ttl=int(os.getenv("SAA_SESSION_TTL","28800"))
        if not self.db.one("SELECT id FROM users LIMIT 1"):
            pw=os.getenv("SAA_BOOTSTRAP_PASSWORD","")
            if len(pw)<14 or pw=="CHANGE_THIS_BEFORE_FIRST_RUN": raise RuntimeError("Set a strong SAA_BOOTSTRAP_PASSWORD (14+ chars) before first run")
            self.db.execute("INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
                (os.getenv("SAA_BOOTSTRAP_USER","founder"),password_hash(pw),"admin",int(time.time())))
    def audit(self, actor, action, target, detail=""):
        self.db.execute("INSERT INTO audit(actor,action,target,detail,created_at) VALUES(?,?,?,?,?)",
            (actor,action,target,detail[:1000],int(time.time())))
APP=None
class Handler(BaseHTTPRequestHandler):
    server_version="SAA-Domain/0.3.0"
    def log_message(self, fmt, *args): pass
    def send_json(self, status, obj, headers=None):
        b=json.dumps(obj).encode()
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(b))); self.security_headers()
        for k,v in (headers or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(b)
    def security_headers(self):
        self.send_header("X-Content-Type-Options","nosniff"); self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Frame-Options","DENY"); self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
    def body(self):
        try: n=int(self.headers.get("Content-Length","0"))
        except ValueError: raise ValueError("Invalid Content-Length")
        if n<0 or n>65536: raise ValueError("Request body too large")
        raw=self.rfile.read(n)
        return json.loads(raw or b"{}")
    def auth(self):
        cookie=SimpleCookie(self.headers.get("Cookie",""))
        morsel=cookie.get("saa_session")
        if not morsel: return None
        token=unsign(morsel.value,APP.secret)
        if not token: return None
        row=APP.db.one("SELECT u.id,u.username,u.role,s.csrf FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?",
            (token_hash(token),int(time.time())))
        return dict(row) if row else None
    def require(self, roles=("admin","operator","viewer")):
        u=self.auth()
        if not u: self.send_json(401,{"error":"Authentication required"}); return None
        if u["role"] not in roles: self.send_json(403,{"error":"Insufficient role"}); return None
        if self.command not in ("GET","HEAD") and self.path not in ("/api/login","/api/logout"):
            if self.headers.get("X-CSRF-Token") != u["csrf"]:
                self.send_json(403,{"error":"CSRF validation failed"}); return None
        return u
    def do_GET(self):
        path=urllib.parse.urlparse(self.path).path
        if path=="/": return self.static("index.html")
        if path.startswith("/static/"): return self.static(path.removeprefix("/static/"))
        if path=="/api/health":
            return self.send_json(200,{"status":"ok","version":"0.3.0","public_authority_active":False,"features":{"management_api":True,"sqlite":True,"powerdns_adapter":True,"powerdns_sync_endpoint":True,"record_update_api":True,"bind_export":True,"dns_txt_verification":True,"persistent_sync_status":True,"manual_sync_retry":True,"dnssec_operational":False,"secondary_ns_operational":False}})
        u=self.require()
        if not u:return
        if path=="/api/me": return self.send_json(200,{"username":u["username"],"role":u["role"],"csrf":u["csrf"]})
        if path.startswith("/api/domains/") and path.endswith("/export"):
            did=path.split("/")[3]
            d=APP.db.one("SELECT * FROM domains WHERE id=?",(did,))
            if not d:return self.send_json(404,{"error":"Domain not found"})
            z=APP.db.one("SELECT * FROM zones WHERE domain_id=?",(did,))
            records=[dict(x) for x in APP.db.all("SELECT * FROM records WHERE zone_id=? ORDER BY name,type",(z["id"],))]
            ns_config=os.getenv("POWERDNS_NAMESERVERS","").strip()
            ns_values=ns_config.split(",") if ns_config else [f"ns1.{d['name']}",f"ns2.{d['name']}"]
            ns_values=[x.strip().rstrip(".")+"." for x in ns_values if x.strip()]
            content=bind_zone(d["name"],z["serial"],records,ns_values).encode()
            self.send_response(200); self.send_header("Content-Type","text/dns; charset=utf-8")
            self.send_header("Content-Disposition",f'attachment; filename="{d["name"]}.zone"')
            self.send_header("Content-Length",str(len(content))); self.security_headers(); self.end_headers(); self.wfile.write(content); return
        if path=="/api/domains":
            rows=APP.db.all("SELECT id,name,status,expires_on,verified_at,created_at FROM domains ORDER BY name")
            return self.send_json(200,{"domains":[dict(x) for x in rows]})
        if path.startswith("/api/domains/"):
            did=path.split("/")[-1]
            d=APP.db.one("SELECT * FROM domains WHERE id=?",(did,))
            if not d:return self.send_json(404,{"error":"Domain not found"})
            z=APP.db.one("SELECT * FROM zones WHERE domain_id=?",(did,))
            records=APP.db.all("SELECT * FROM records WHERE zone_id=? ORDER BY name,type",(z["id"],)) if z else []
            return self.send_json(200,{"domain":dict(d),"zone":dict(z) if z else None,"records":[dict(x) for x in records]})
        if path=="/api/sync-jobs":
            rows=APP.db.all("SELECT j.id,j.status,j.attempts,j.requested_by,j.requested_at,j.completed_at,j.next_retry_at,j.error,j.result,d.name AS domain FROM sync_jobs j JOIN zones z ON z.id=j.zone_id JOIN domains d ON d.id=z.domain_id ORDER BY j.id DESC LIMIT 100")
            return self.send_json(200,{"jobs":[dict(x) for x in rows]})
        if path=="/api/audit":
            rows=APP.db.all("SELECT actor,action,target,detail,created_at FROM audit ORDER BY id DESC LIMIT 200")
            return self.send_json(200,{"events":[dict(x) for x in rows]})
        return self.send_json(404,{"error":"Not found"})
    def static(self, name):
        p=(BASE/"apps/dashboard"/name).resolve()
        if not str(p).startswith(str((BASE/"apps/dashboard").resolve())) or not p.is_file():
            self.send_error(404); return
        data=p.read_bytes(); self.send_response(200)
        self.send_header("Content-Type",mimetypes.guess_type(str(p))[0] or "application/octet-stream")
        self.send_header("Content-Length",str(len(data))); self.security_headers(); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        path=urllib.parse.urlparse(self.path).path
        try: data=self.body()
        except Exception as e: return self.send_json(400,{"error":str(e)})
        if path=="/api/login":
            username=str(data.get("username",""))[:80]
            now=int(time.time())
            throttle=APP.db.one("SELECT * FROM login_throttle WHERE username=?",(username,))
            if throttle and throttle["locked_until"]>now:
                return self.send_json(429,{"error":"Too many failed login attempts; try again later","retry_after":throttle["locked_until"]-now})
            user=APP.db.one("SELECT * FROM users WHERE username=?",(username,))
            if not user or not password_verify(str(data.get("password","")),user["password_hash"]):
                if not throttle or now-throttle["window_started"]>=900:
                    APP.db.execute("INSERT INTO login_throttle(username,failures,window_started,locked_until) VALUES(?,?,?,0) ON CONFLICT(username) DO UPDATE SET failures=1,window_started=excluded.window_started,locked_until=0",(username,1,now))
                    failures=1
                else:
                    failures=throttle["failures"]+1
                    locked=now+900 if failures>=8 else throttle["locked_until"]
                    APP.db.execute("UPDATE login_throttle SET failures=?,locked_until=? WHERE username=?",(failures,locked,username))
                if failures>=8:
                    return self.send_json(429,{"error":"Too many failed login attempts; try again later","retry_after":900})
                return self.send_json(401,{"error":"Invalid username or password"})
            APP.db.execute("DELETE FROM login_throttle WHERE username=?",(username,))
            token=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(24)
            APP.db.execute("INSERT INTO sessions(token_hash,user_id,csrf,expires_at) VALUES(?,?,?,?)",
                (token_hash(token),user["id"],csrf,int(time.time())+APP.ttl))
            APP.audit(user["username"],"login","session")
            secure="; Secure" if os.getenv("SAA_COOKIE_SECURE","true").lower() in ("1","true","yes") else ""
            return self.send_json(200,{"ok":True,"csrf":csrf},{"Set-Cookie":f"saa_session={sign(token,APP.secret)}; HttpOnly; SameSite=Strict; Path=/; Max-Age={APP.ttl}{secure}"})
        u=self.require(("admin","operator"))
        if not u:return
        if path=="/api/logout":
            c=SimpleCookie(self.headers.get("Cookie","")); m=c.get("saa_session")
            if m:
                token=unsign(m.value,APP.secret)
                if token: APP.db.execute("DELETE FROM sessions WHERE token_hash=?",(token_hash(token),))
            return self.send_json(200,{"ok":True},{"Set-Cookie":"saa_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"})
        if path=="/api/domains":
            try:
                name=domain_name(str(data.get("name","")))
                challenge="saa-domain-verification="+secrets.token_urlsafe(24)
                now=int(time.time())
                cur=APP.db.execute("INSERT INTO domains(name,status,ownership_token,expires_on,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                    (name,"pending",challenge,data.get("expires_on"),str(data.get("notes",""))[:1000],now,now))
                zid=APP.db.execute("INSERT INTO zones(domain_id,serial,created_at,updated_at) VALUES(?,?,?,?)",(cur.lastrowid,1,now,now)).lastrowid
                APP.audit(u["username"],"domain.create",name)
                return self.send_json(201,{"id":cur.lastrowid,"name":name,"status":"pending","verification_txt":{"name":"_saa-verify."+name,"value":challenge},"zone_id":zid})
            except Exception as e:return self.send_json(400,{"error":str(e)})
        if path.endswith("/verify") and path.startswith("/api/domains/"):
            did=path.split("/")[3]; d=APP.db.one("SELECT * FROM domains WHERE id=?",(did,))
            if not d:return self.send_json(404,{"error":"Domain not found"})
            try:
                if not verify_domain_txt(d["name"],d["ownership_token"]):
                    return self.send_json(409,{"error":"Public TXT challenge not found or does not match","record":"_saa-verify."+d["name"],"expected_value":d["ownership_token"]})
            except Exception as e:
                return self.send_json(502,{"error":"DNS TXT lookup failed","detail":str(e)[:300]})
            APP.db.execute("UPDATE domains SET status='verified',verified_at=?,updated_at=? WHERE id=?",(int(time.time()),int(time.time()),did))
            APP.audit(u["username"],"domain.verify",d["name"])
            return self.send_json(200,{"ok":True,"status":"verified","note":"The expected TXT challenge was found through a configured recursive DNS resolver."})
        if path.startswith("/api/domains/") and path.endswith("/sync"):
            did=path.split("/")[3]
            d=APP.db.one("SELECT * FROM domains WHERE id=?",(did,))
            if not d:return self.send_json(404,{"error":"Domain not found"})
            if d["status"]!="verified":return self.send_json(409,{"error":"Verify domain ownership before syncing to authoritative DNS"})
            z=APP.db.one("SELECT * FROM zones WHERE domain_id=?",(did,))
            job=APP.db.execute("INSERT INTO sync_jobs(zone_id,status,attempts,requested_by,requested_at) VALUES(?,'pending',0,?,?)",(z["id"],u["username"],int(time.time()))).lastrowid
            return self.run_sync_job(job,d,z,u["username"])
        if path=="/api/sync-jobs/retry":
            jobs=APP.db.all("SELECT j.id,z.id AS zone_id,d.id AS domain_id FROM sync_jobs j JOIN zones z ON z.id=j.zone_id JOIN domains d ON d.id=z.domain_id WHERE j.status='failed' AND j.next_retry_at<=? ORDER BY j.id LIMIT 20",(int(time.time()),))
            results=[]
            for jobrow in jobs:
                d=APP.db.one("SELECT * FROM domains WHERE id=?",(jobrow["domain_id"],))
                z=APP.db.one("SELECT * FROM zones WHERE id=?",(jobrow["zone_id"],))
                if d and z and d["status"]=="verified":
                    result=self.run_sync_job(jobrow["id"],d,z,u["username"],respond=False)
                    results.append(result)
            return self.send_json(200,{"retried":len(results),"results":results})
        if path.startswith("/api/domains/") and path.endswith("/records"):
            did=path.split("/")[3]; d=APP.db.one("SELECT * FROM domains WHERE id=?",(did,))
            if not d:return self.send_json(404,{"error":"Domain not found"})
            z=APP.db.one("SELECT * FROM zones WHERE domain_id=?",(did,))
            try:
                name=record_name(str(data.get("name","@")),d["name"])
                typ,content,ttl,priority=validate_record(str(data.get("type","")),str(data.get("content","")),data.get("ttl",3600),data.get("priority",0))
                if APP.db.one("SELECT id FROM records WHERE zone_id=? AND name=? AND ((?='CNAME' AND type!='CNAME') OR (?!='CNAME' AND type='CNAME'))",(z["id"],name,typ,typ)):
                    raise ValueError("CNAME cannot coexist with other record types at the same owner name")
                now=int(time.time())
                cur=APP.db.execute("INSERT INTO records(zone_id,name,type,content,ttl,priority,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",(z["id"],name,typ,content,ttl,priority,now,now))
                serial=next_serial(z["serial"]); APP.db.execute("UPDATE zones SET serial=?,updated_at=? WHERE id=?",(serial,now,z["id"]))
                APP.audit(u["username"],"record.create",name,typ)
                return self.send_json(201,{"id":cur.lastrowid,"serial":serial})
            except Exception as e:return self.send_json(400,{"error":str(e)})
        return self.send_json(404,{"error":"Not found"})
    def run_sync_job(self, job_id, domain, zone, actor, respond=True):
        records=[dict(x) for x in APP.db.all("SELECT * FROM records WHERE zone_id=? ORDER BY name,type",(zone["id"],))]
        managed=[dict(x) for x in APP.db.all("SELECT name,type FROM managed_rrsets WHERE zone_id=?",(zone["id"],))]
        ns_config=os.getenv("POWERDNS_NAMESERVERS","").strip()
        ns_values=ns_config.split(",") if ns_config else [f"ns1.{domain['name']}",f"ns2.{domain['name']}"]
        nameservers=[x.strip().rstrip(".")+"." for x in ns_values if x.strip()]
        now=int(time.time())
        APP.db.execute("UPDATE sync_jobs SET status='pending',attempts=attempts+1,requested_by=?,requested_at=?,error='' WHERE id=?",(actor,now,job_id))
        try:
            result=configured_powerdns().sync_zone(domain["name"],records,nameservers,managed)
            new_managed=result.pop("managed_rrsets")
            APP.db.execute("DELETE FROM managed_rrsets WHERE zone_id=?",(zone["id"],))
            for item in new_managed:
                APP.db.execute("INSERT INTO managed_rrsets(zone_id,name,type) VALUES(?,?,?)",(zone["id"],item["name"],item["type"]))
            APP.db.execute("UPDATE sync_jobs SET status='succeeded',completed_at=?,next_retry_at=0,error='',result=? WHERE id=?",(now,json.dumps(result),job_id))
            APP.audit(actor,"zone.sync",domain["name"],json.dumps(result))
            payload={"ok":True,"job_id":job_id,**result}
            if respond:return self.send_json(200,payload)
            return payload
        except Exception as exc:
            attempts=APP.db.one("SELECT attempts FROM sync_jobs WHERE id=?",(job_id,))["attempts"]
            delay=min(3600,30*(2**min(max(attempts-1,0),7)))
            message=str(exc)[:300]
            APP.db.execute("UPDATE sync_jobs SET status='failed',completed_at=?,next_retry_at=?,error=?,result='{}' WHERE id=?",(now,now+delay,message,job_id))
            APP.audit(actor,"zone.sync.failed",domain["name"],message)
            payload={"ok":False,"job_id":job_id,"error":"PowerDNS synchronization failed","detail":message,"retry_after":delay}
            if respond:return self.send_json(502,payload)
            return payload
    def do_DELETE(self):
        path=urllib.parse.urlparse(self.path).path
        u=self.require(("admin","operator"))
        if not u:return
        if path.startswith("/api/records/"):
            rid=path.split("/")[-1]; r=APP.db.one("SELECT r.*,z.serial FROM records r JOIN zones z ON z.id=r.zone_id WHERE r.id=?",(rid,))
            if not r:return self.send_json(404,{"error":"Record not found"})
            APP.db.execute("DELETE FROM records WHERE id=?",(rid,))
            APP.db.execute("UPDATE zones SET serial=?,updated_at=? WHERE id=?",(next_serial(r["serial"]),int(time.time()),r["zone_id"]))
            APP.audit(u["username"],"record.delete",r["name"],r["type"])
            return self.send_json(200,{"ok":True})
        return self.send_json(404,{"error":"Not found"})
    def do_PUT(self):
        path=urllib.parse.urlparse(self.path).path
        u=self.require(("admin",))
        if not u:return
        try: data=self.body()
        except Exception as e:return self.send_json(400,{"error":str(e)})
        if path.startswith("/api/records/"):
            rid=path.split("/")[-1]
            existing=APP.db.one("SELECT r.*,z.domain_id,z.serial,d.name AS domain_name FROM records r JOIN zones z ON z.id=r.zone_id JOIN domains d ON d.id=z.domain_id WHERE r.id=?",(rid,))
            if not existing:return self.send_json(404,{"error":"Record not found"})
            try:
                name=record_name(str(data.get("name",existing["name"])),existing["domain_name"])
                typ,content,ttl,priority=validate_record(str(data.get("type",existing["type"])),str(data.get("content",existing["content"])),data.get("ttl",existing["ttl"]),data.get("priority",existing["priority"]))
                if typ=="CNAME" and APP.db.one("SELECT id FROM records WHERE zone_id=? AND name=? AND type!='CNAME' AND id!=?",(existing["zone_id"],name,rid)):
                    raise ValueError("CNAME cannot coexist with other record types at the same owner name")
                if typ!="CNAME" and APP.db.one("SELECT id FROM records WHERE zone_id=? AND name=? AND type='CNAME' AND id!=?",(existing["zone_id"],name,rid)):
                    raise ValueError("Other record types cannot coexist with CNAME at the same owner name")
                now=int(time.time()); serial=next_serial(existing["serial"])
                APP.db.execute("UPDATE records SET name=?,type=?,content=?,ttl=?,priority=?,updated_at=? WHERE id=?",(name,typ,content,ttl,priority,now,rid))
                APP.db.execute("UPDATE zones SET serial=?,updated_at=? WHERE id=?",(serial,now,existing["zone_id"]))
                APP.audit(u["username"],"record.update",name,typ)
                return self.send_json(200,{"ok":True,"id":int(rid),"serial":serial})
            except Exception as e:return self.send_json(400,{"error":str(e)})
        if path=="/api/restore":
            try:
                payload=data
                if not isinstance(payload,dict) or "domains" not in payload: raise ValueError("Invalid backup structure")
                # Restore is intentionally additive; never silently deletes existing zones.
                count=0
                for item in payload["domains"]:
                    name=domain_name(item["name"])
                    if APP.db.one("SELECT id FROM domains WHERE name=?",(name,)): continue
                    now=int(time.time()); token=item.get("ownership_token","restored-pending")
                    cur=APP.db.execute("INSERT INTO domains(name,status,ownership_token,created_at,updated_at) VALUES(?,?,?,?,?)",(name,"pending",token,now,now))
                    z=APP.db.execute("INSERT INTO zones(domain_id,serial,created_at,updated_at) VALUES(?,?,?,?)",(cur.lastrowid,1,now,now)).lastrowid
                    for r in item.get("records",[]):
                        rn=record_name(r["name"],name); typ,c,ttl,pri=validate_record(r["type"],r["content"],r.get("ttl",3600),r.get("priority",0))
                        APP.db.execute("INSERT INTO records(zone_id,name,type,content,ttl,priority,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",(z,rn,typ,c,ttl,pri,now,now))
                    count+=1
                APP.audit(u["username"],"backup.restore","database",str(count))
                return self.send_json(200,{"restored_domains":count,"mode":"additive"})
            except Exception as e:return self.send_json(400,{"error":str(e)})
        return self.send_json(404,{"error":"Not found"})
    def do_GET_export(self):
        pass
    def do_OPTIONS(self): self.send_json(204,{})
def main():
    global APP
    APP=App()
    host=os.getenv("SAA_BIND","127.0.0.1"); port=int(os.getenv("SAA_PORT","8080"))
    print(f"SAA-DOMAIN-SYSTEM listening on {host}:{port}")
    ThreadingHTTPServer((host,port),Handler).serve_forever()
