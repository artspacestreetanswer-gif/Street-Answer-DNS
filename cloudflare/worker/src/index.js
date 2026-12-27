const JSON_HEADERS = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" };
const HOP_BY_HOP = new Set(["connection","keep-alive","proxy-authenticate","proxy-authorization","te","trailer","transfer-encoding","upgrade"]);
function json(data, status=200) { return new Response(JSON.stringify(data), { status, headers: JSON_HEADERS }); }
function normalizeHostname(value) { return String(value || "").trim().toLowerCase().replace(/\.$/, ""); }
export function isAllowedHostname(hostname, parent) {
  const host=normalizeHostname(hostname), root=normalizeHostname(parent);
  if (!root || !host.endsWith("."+root)) return false;
  const label=host.slice(0,-(root.length+1));
  if (!label || label.length>253) return false;
  return label.split(".").every(part=>part.length>=1 && part.length<=63 && /^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/.test(part));
}
export function normalizeUpstream(value) {
  let url; try { url=new URL(value); } catch { throw new Error("upstream must be a valid URL"); }
  if(url.protocol!=="https:") throw new Error("upstream must use HTTPS");
  if(url.username||url.password) throw new Error("upstream credentials are not allowed");
  if(url.port&&url.port!=="443") throw new Error("only HTTPS port 443 is allowed");
  const host=url.hostname.toLowerCase();
  if(host==="localhost"||host.endsWith(".localhost")||host.endsWith(".local")||
    /^127\./.test(host)||/^10\./.test(host)||/^192\.168\./.test(host)||
    /^169\.254\./.test(host)||/^172\.(1[6-9]|2[0-9]|3[01])\./.test(host)||
    host==="0.0.0.0"||host==="::1"||host.startsWith("[fc")||host.startsWith("[fd"))
    throw new Error("private or local upstreams are not allowed");
  url.hash=""; return url.toString().replace(/\/$/,"");
}
function authorized(request,env) {
  const expected=env.SAA_ADMIN_TOKEN, supplied=request.headers.get("authorization")||"";
  return typeof expected==="string"&&expected.length>=32&&supplied.startsWith("Bearer ")&&supplied.slice(7)===expected;
}
async function admin(request,env,url) {
  if(!authorized(request,env)) return json({error:"Unauthorized"},401);
  if(!env.DB) return json({error:"D1 database binding is missing"},503);
  if(request.method==="GET"&&url.pathname==="/v1/hostnames") {
    const result=await env.DB.prepare("SELECT hostname, upstream, status, created_at, updated_at FROM hostnames ORDER BY hostname").all();
    return json({hostnames:result.results||[]});
  }
  if(request.method==="POST"&&url.pathname==="/v1/hostnames") {
    let body; try { body=await request.json(); } catch { return json({error:"Invalid JSON"},400); }
    const hostname=normalizeHostname(body.hostname);
    if(!isAllowedHostname(hostname,env.SAA_PARENT_DOMAIN)) return json({error:"Hostname must be a subdomain of the configured SAA parent domain"},400);
    let upstream; try { upstream=normalizeUpstream(body.upstream); } catch(error) { return json({error:error.message},400); }
    const now=new Date().toISOString();
    try {
      await env.DB.prepare("INSERT INTO hostnames (hostname, upstream, status, created_at, updated_at) VALUES (?, ?, 'active', ?, ?) ON CONFLICT(hostname) DO UPDATE SET upstream=excluded.upstream, status='active', updated_at=excluded.updated_at").bind(hostname,upstream,now,now).run();
      await env.DB.prepare("INSERT INTO audit_log (action, hostname, detail, created_at) VALUES ('hostname.upsert', ?, ?, ?)").bind(hostname,upstream,now).run();
      return json({hostname,upstream,status:"active"},201);
    } catch { return json({error:"Could not save hostname"},500); }
  }
  const match=url.pathname.match(/^\/v1\/hostnames\/([^/]+)$/);
  if(request.method==="DELETE"&&match) {
    const hostname=normalizeHostname(decodeURIComponent(match[1]));
    if(!isAllowedHostname(hostname,env.SAA_PARENT_DOMAIN)) return json({error:"Hostname outside configured parent domain"},400);
    const result=await env.DB.prepare("DELETE FROM hostnames WHERE hostname = ?").bind(hostname).run();
    await env.DB.prepare("INSERT INTO audit_log (action, hostname, detail, created_at) VALUES ('hostname.delete', ?, '', ?)").bind(hostname,new Date().toISOString()).run();
    return json({deleted:(result.meta?.changes||0)>0});
  }
  return json({error:"Not found"},404);
}
async function proxy(request,env,hostname) {
  if(!env.DB) return new Response("Routing database unavailable",{status:503});
  const row=await env.DB.prepare("SELECT upstream FROM hostnames WHERE hostname = ? AND status = 'active'").bind(hostname).first();
  if(!row) return new Response("SAA hostname not provisioned",{status:404});
  const destination=new URL(row.upstream), incoming=new URL(request.url);
  destination.pathname=incoming.pathname; destination.search=incoming.search;
  const headers=new Headers(request.headers);
  for(const name of HOP_BY_HOP) headers.delete(name);
  headers.delete("host"); headers.set("x-forwarded-host",hostname); headers.set("x-forwarded-proto","https");
  const upstreamRequest=new Request(destination,{method:request.method,headers,body:["GET","HEAD"].includes(request.method)?undefined:request.body,redirect:"manual"});
  const response=await fetch(upstreamRequest), responseHeaders=new Headers(response.headers);
  for(const name of HOP_BY_HOP) responseHeaders.delete(name);
  responseHeaders.set("x-saa-routed-host",hostname);
  return new Response(response.body,{status:response.status,statusText:response.statusText,headers:responseHeaders});
}
export default {
  async fetch(request,env) {
    const url=new URL(request.url);
    if(url.pathname==="/healthz") return json({status:"ok",service:"saa-domain-router",version:"0.1.0"});
    if(url.pathname.startsWith("/v1/")) return admin(request,env,url);
    const hostname=normalizeHostname(request.headers.get("host")||url.hostname);
    if(!isAllowedHostname(hostname,env.SAA_PARENT_DOMAIN)) return new Response("Unknown SAA domain",{status:404});
    try { return await proxy(request,env,hostname); }
    catch { return new Response("SAA upstream unavailable",{status:502}); }
  }
};
