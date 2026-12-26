#!/usr/bin/env python3
import os, sqlite3, json, time, pathlib
db=os.getenv("SAA_DATABASE","./data/saa-domain.sqlite3")
out=pathlib.Path("backups"); out.mkdir(exist_ok=True)
if not pathlib.Path(db).exists(): raise SystemExit(f"Database not found: {db}")
con=sqlite3.connect(db); con.row_factory=sqlite3.Row
domains=[]
for d in con.execute("SELECT * FROM domains"):
    z=con.execute("SELECT * FROM zones WHERE domain_id=?",(d["id"],)).fetchone()
    records=[dict(r) for r in con.execute("SELECT name,type,content,ttl,priority FROM records WHERE zone_id=?",(z["id"],))] if z else []
    domains.append({"name":d["name"],"status":d["status"],"ownership_token":d["ownership_token"],"expires_on":d["expires_on"],"records":records})
path=out/f"saa-domain-{time.strftime('%Y%m%d-%H%M%S')}.json"
path.write_text(json.dumps({"version":1,"created_at":int(time.time()),"domains":domains},indent=2))
print(path)
