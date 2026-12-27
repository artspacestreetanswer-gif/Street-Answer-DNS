import { CONSOLE_HTML } from "./console.js";
const JSON_HEADERS = { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" };
const HOP_BY_HOP = new Set(["connection","keep-alive","proxy-authenticate","proxy-authorization","te","trailer","transfer-encoding","upgrade"]);
const CF_API = "https://api.cloudflare.com/client/v4";
const OWNERSHIP_MARKER = "managed-by:saa-domain-router";
function json(data,status=200){return new Response(JSON.stringify(data),{status,headers:JSON_HEADERS});}
function normalizeHostname(value){return String(value||"").trim().toLowerCase().replace(/\.$/,"");}
export function isAllowedHostname(hostname,parent){
 const host=normalizeHostname(hostname),root=normalizeHostname(parent);
 if(!root||!host.endsWith("."+root))return false;
 const label=host.slice(0,-(root.length+1));
 if(!label||label.length>253)return false;
 return label.split(".").every(part=>part.length>=1&&part.length<=63&&/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/.test(part));
}
export function normalizeUpstream(value){
 let url;try{url=new URL(value);}catch{throw new Error("upstream must be a valid URL");}
 if(url.protocol!=="https:")throw new Error("upstream must use HTTPS");
 if(url.username||url.password)throw new Error("upstream credentials are not allowed");
 if(url.port&&url.port!=="443")throw new Error("only HTTPS port 443 is allowed");
 const host=url.hostname.toLowerCase();
 if(!host.includes(".")||host==="localhost"||host.endsWith(".localhost")||host.endsWith(".local")||
  host.endsWith(".internal")||host.endsWith(".test")||host.endsWith(".invalid")||
  /^\d{1,3}(?:\.\d{1,3}){3}$/.test(host)||host.startsWith("[")||host.includes(":"))
  throw new Error("upstream must use a public DNS hostname, not an IP literal or local name");
 url.hash="";return url.toString().replace(/\/$/,"");
}
function authorized(request,env){
 const expected=env.SAA_ADMIN_TOKEN,supplied=request.headers.get("authorization")||"";
 if(typeof expected!=="string"||expected.length<32||!supplied.startsWith("Bearer "))return false;
 const actual=supplied.slice(7);if(actual.length!==expected.length)return false;
 let mismatch=0;for(let i=0;i<expected.length;i++)mismatch|=expected.charCodeAt(i)^actual.charCodeAt(i);
 return mismatch===0;
}
async function rateLimit(request,env){
 if(!env.DB||!env.SAA_ADMIN_TOKEN)return false;
 const ip=request.headers.get("cf-connecting-ip")||"unknown";
 const digest=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(env.SAA_ADMIN_TOKEN+":"+ip));
 const key=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("");
 const windowStart=Math.floor(Date.now()/60000)*60;
 const row=await env.DB.prepare("INSERT INTO api_rate_limits (key, window_start, request_count) VALUES (?, ?, 1) ON CONFLICT(key) DO UPDATE SET request_count = CASE WHEN api_rate_limits.window_start = excluded.window_start THEN api_rate_limits.request_count + 1 ELSE 1 END, window_start = excluded.window_start RETURNING request_count").bind(key,windowStart).first();
 return Number(row?.request_count||0)<=60;
}
async function cloudflareRequest(env,path,options={}){
 if(!env.CF_API_TOKEN||!env.CF_ZONE_ID)throw new Error("Cloudflare API is not configured");
 const response=await fetch(CF_API+path,{...options,headers:{
  "authorization":"Bearer "+env.CF_API_TOKEN,"content-type":"application/json",...(options.headers||{})
 }});
 let data;try{data=await response.json();}catch{throw new Error("Cloudflare API returned invalid JSON");}
 if(!response.ok||!data.success)throw new Error(data.errors?.[0]?.message||"Cloudflare API request failed");
 return data.result;
}
export async function ensureWildcardDns(env){
 const parent=normalizeHostname(env.SAA_PARENT_DOMAIN),target=normalizeHostname(env.SAA_ROUTER_TARGET);
 if(!parent||!target||!target.includes(".")||target.includes("/")||target.includes(":"))throw new Error("Parent domain and router workers.dev hostname must be configured");
 const name="*."+parent,query="/zones/"+encodeURIComponent(env.CF_ZONE_ID)+"/dns_records?name="+encodeURIComponent(name);
 const records=await cloudflareRequest(env,query);
 const owned=records.find(record=>(record.comment||"").includes(OWNERSHIP_MARKER));
 if(records.length&&!owned)throw new Error("Wildcard DNS record already exists and is not managed by SAA");
 const payload={type:"CNAME",name,content:target,ttl:1,proxied:true,comment:OWNERSHIP_MARKER};
 if(owned){
  if(owned.content!==target||owned.proxied!==true)return await cloudflareRequest(env,"/zones/"+encodeURIComponent(env.CF_ZONE_ID)+"/dns_records/"+encodeURIComponent(owned.id),{method:"PATCH",body:JSON.stringify(payload)});
  return owned;
 }
 return await cloudflareRequest(env,"/zones/"+encodeURIComponent(env.CF_ZONE_ID)+"/dns_records",{method:"POST",body:JSON.stringify(payload)});
}
export async function ensureWorkerRoute(env){
 const parent=normalizeHostname(env.SAA_PARENT_DOMAIN),script=env.CF_WORKER_SCRIPT||"saa-domain-router";
 if(!parent)throw new Error("SAA_PARENT_DOMAIN is not configured");
 const pattern="*."+parent+"/*",base="/zones/"+encodeURIComponent(env.CF_ZONE_ID)+"/workers/routes";
 const routes=await cloudflareRequest(env,base);
 const existing=routes.find(route=>route.pattern===pattern);
 if(existing){
  if(existing.script!==script)throw new Error("Wildcard Worker route is already assigned to another script");
  return existing;
 }
 return await cloudflareRequest(env,base,{method:"POST",body:JSON.stringify({pattern,script})});
}
export async function bootstrapRouter(env){
 const route=await ensureWorkerRoute(env);
 const dns=await ensureWildcardDns(env);
 return {route:{pattern:route.pattern,script:route.script},dns:{name:dns.name,target:dns.content,proxied:dns.proxied}};
}
async function admin(request,env,url){
 if(!env.DB)return json({error:"D1 database binding is missing"},503);
 let allowed=false;try{allowed=await rateLimit(request,env);}catch{return json({error:"Rate limiter unavailable"},503);}
 if(!allowed)return json({error:"Rate limit exceeded; retry in the next minute"},429);
 if(!authorized(request,env))return json({error:"Unauthorized"},401);
 if(request.method==="POST"&&url.pathname==="/v1/bootstrap"){
  try{return json({status:"ready",infrastructure:await bootstrapRouter(env)});}
  catch(error){return json({error:error.message||"Router bootstrap failed"},502);}
 }
 if(request.method==="GET"&&url.pathname==="/v1/hostnames"){
  const result=await env.DB.prepare("SELECT hostname, upstream, status, created_at, updated_at FROM hostnames ORDER BY hostname").all();
  return json({hostnames:result.results||[]});
 }
 if(request.method==="POST"&&url.pathname==="/v1/hostnames"){
  let body;try{body=await request.json();}catch{return json({error:"Invalid JSON"},400);}
  const hostname=normalizeHostname(body.hostname);
  if(!isAllowedHostname(hostname,env.SAA_PARENT_DOMAIN))return json({error:"Hostname must be a subdomain of the configured SAA parent domain"},400);
  let upstream;try{upstream=normalizeUpstream(body.upstream);}catch(error){return json({error:error.message},400);}
  const now=new Date().toISOString();
  try{
   await env.DB.prepare("INSERT INTO hostnames (hostname, upstream, status, created_at, updated_at) VALUES (?, ?, 'active', ?, ?) ON CONFLICT(hostname) DO UPDATE SET upstream=excluded.upstream, status='active', updated_at=excluded.updated_at").bind(hostname,upstream,now,now).run();
   await env.DB.prepare("INSERT INTO audit_log (action, hostname, detail, created_at) VALUES ('hostname.upsert', ?, ?, ?)").bind(hostname,upstream,now).run();
   return json({hostname,upstream,status:"active",routing:"wildcard Worker route"},201);
  }catch{return json({error:"Could not save hostname mapping"},500);}
 }
 const match=url.pathname.match(/^\/v1\/hostnames\/([^/]+)$/);
 if(request.method==="DELETE"&&match){
  let hostname;try{hostname=normalizeHostname(decodeURIComponent(match[1]));}catch{return json({error:"Invalid hostname"},400);}
  if(!isAllowedHostname(hostname,env.SAA_PARENT_DOMAIN))return json({error:"Hostname outside configured parent domain"},400);
  try{
   const result=await env.DB.prepare("DELETE FROM hostnames WHERE hostname = ?").bind(hostname).run();
   await env.DB.prepare("INSERT INTO audit_log (action, hostname, detail, created_at) VALUES ('hostname.delete', ?, ?, ?)").bind(hostname,"Registry mapping deleted; shared wildcard DNS retained",new Date().toISOString()).run();
   return json({deleted:(result.meta?.changes||0)>0,dns_record_removed:false});
  }catch{return json({error:"Could not delete hostname mapping"},500);}
 }
 return json({error:"Not found"},404);
}
async function proxy(request,env,hostname){
 if(!env.DB)return new Response("Routing database unavailable",{status:503});
 const row=await env.DB.prepare("SELECT upstream FROM hostnames WHERE hostname = ? AND status = 'active'").bind(hostname).first();
 if(!row)return new Response("SAA hostname not provisioned",{status:404});
 const destination=new URL(row.upstream),incoming=new URL(request.url);
 destination.pathname=destination.pathname.replace(/\/$/,"")+incoming.pathname;
 destination.search=incoming.search;
 const headers=new Headers(request.headers);
 for(const name of HOP_BY_HOP)headers.delete(name);
 for(const name of ["host","x-forwarded-host","x-forwarded-proto","x-forwarded-for","forwarded"])headers.delete(name);
 headers.set("x-forwarded-host",hostname);headers.set("x-forwarded-proto",incoming.protocol.slice(0,-1));
 const upstreamRequest=new Request(destination,{method:request.method,headers,body:["GET","HEAD"].includes(request.method)?undefined:request.body,redirect:"manual"});
 const response=await fetch(upstreamRequest),responseHeaders=new Headers(response.headers);
 for(const name of HOP_BY_HOP)responseHeaders.delete(name);
 const location=responseHeaders.get("location");
 if(location&&[301,302,303,307,308].includes(response.status)){
  try{const redirected=new URL(location,destination);if(redirected.origin===destination.origin){redirected.protocol=incoming.protocol;redirected.host=hostname;responseHeaders.set("location",redirected.toString());}}catch{}
 }
 responseHeaders.set("x-saa-routed-host",hostname);
 return new Response(response.body,{status:response.status,statusText:response.statusText,headers:responseHeaders});
}
export default{
 async fetch(request,env){
  const url=new URL(request.url);
  const hostname=normalizeHostname(request.headers.get("host")||url.hostname);
  const controlHost=normalizeHostname(env.SAA_ROUTER_TARGET);
  if(controlHost&&hostname===controlHost){
   if(url.pathname==="/healthz")return json({status:"ok",service:"saa-domain-router",version:"0.8.1"});
   if(url.pathname==="/"||url.pathname==="/console")return new Response(CONSOLE_HTML,{headers:{
    "content-type":"text/html; charset=utf-8","cache-control":"no-store",
    "content-security-policy":"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "x-content-type-options":"nosniff","referrer-policy":"no-referrer","x-frame-options":"DENY"
   }});
   if(url.pathname.startsWith("/v1/"))return admin(request,env,url);
   return new Response("Not found",{status:404});
  }
  if(!isAllowedHostname(hostname,env.SAA_PARENT_DOMAIN))return new Response("Unknown SAA domain",{status:404});
  try{return await proxy(request,env,hostname);}catch{return new Response("SAA upstream unavailable",{status:502});}
 }
};
