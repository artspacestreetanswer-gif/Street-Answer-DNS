import test from "node:test";
import assert from "node:assert/strict";
import worker, { isAllowedHostname, normalizeUpstream, ensureWildcardDns, ensureWorkerRoute, bootstrapRouter } from "../src/index.js";
test("accepts nested hostnames only under configured parent",()=>{
 assert.equal(isAllowedHostname("suck.projects.example.org","example.org"),true);
 assert.equal(isAllowedHostname("example.org","example.org"),false);
 assert.equal(isAllowedHostname("suck.evil-example.org","example.org"),false);
});
test("rejects malformed hostname labels",()=>{
 assert.equal(isAllowedHostname("-bad.example.org","example.org"),false);
 assert.equal(isAllowedHostname("bad_.example.org","example.org"),false);
 assert.equal(isAllowedHostname("a..example.org","example.org"),false);
});
test("normalizes secure public DNS upstream URLs",()=>{
 assert.equal(normalizeUpstream("https://project.vercel.app/"),"https://project.vercel.app");
 assert.throws(()=>normalizeUpstream("http://project.example"));
 assert.throws(()=>normalizeUpstream("https://user:pass@example.com"));
 assert.throws(()=>normalizeUpstream("https://127.0.0.1"));
 assert.throws(()=>normalizeUpstream("https://localhost"));
 assert.throws(()=>normalizeUpstream("https://[::1]"));
 assert.throws(()=>normalizeUpstream("https://service.internal"));
});
test("creates one wildcard proxied DNS record",async()=>{
 const original=globalThis.fetch;let calls=[];
 globalThis.fetch=async(url,options={})=>{calls.push({url:String(url),options});if(!options.method)return Response.json({success:true,result:[]});return Response.json({success:true,result:{id:"wildcard-1",name:"*.example.org",content:"router.workers.dev",proxied:true}});};
 try{const result=await ensureWildcardDns({CF_API_TOKEN:"token",CF_ZONE_ID:"zone",SAA_PARENT_DOMAIN:"example.org",SAA_ROUTER_TARGET:"router.workers.dev"});assert.equal(result.name,"*.example.org");assert.equal(result.content,"router.workers.dev");assert.equal(calls[1].options.method,"POST");const payload=JSON.parse(calls[1].options.body);assert.equal(payload.type,"CNAME");assert.equal(payload.proxied,true);assert.equal(payload.comment,"managed-by:saa-domain-router");}
 finally{globalThis.fetch=original;}
});
test("does not overwrite an unmanaged wildcard DNS record",async()=>{
 const original=globalThis.fetch;globalThis.fetch=async()=>Response.json({success:true,result:[{id:"external",name:"*.example.org",comment:"someone else"}]});
 try{await assert.rejects(()=>ensureWildcardDns({CF_API_TOKEN:"token",CF_ZONE_ID:"zone",SAA_PARENT_DOMAIN:"example.org",SAA_ROUTER_TARGET:"router.workers.dev"}),/not managed by SAA/);}
 finally{globalThis.fetch=original;}
});
test("creates wildcard Worker route for configured script",async()=>{
 const original=globalThis.fetch;let calls=[];
 globalThis.fetch=async(url,options={})=>{calls.push({url:String(url),options});if(!options.method)return Response.json({success:true,result:[]});return Response.json({success:true,result:{id:"route-1",pattern:"*.example.org/*",script:"saa-domain-router"}});};
 try{const result=await ensureWorkerRoute({CF_API_TOKEN:"token",CF_ZONE_ID:"zone",SAA_PARENT_DOMAIN:"example.org"});assert.equal(result.pattern,"*.example.org/*");assert.equal(JSON.parse(calls[1].options.body).script,"saa-domain-router");}
 finally{globalThis.fetch=original;}
});
test("refuses to steal a wildcard route owned by another Worker",async()=>{
 const original=globalThis.fetch;globalThis.fetch=async()=>Response.json({success:true,result:[{id:"route-2",pattern:"*.example.org/*",script:"other-worker"}]});
 try{await assert.rejects(()=>ensureWorkerRoute({CF_API_TOKEN:"token",CF_ZONE_ID:"zone",SAA_PARENT_DOMAIN:"example.org"}),/another script/);}
 finally{globalThis.fetch=original;}
});
test("bootstrap installs route before publishing wildcard DNS",async()=>{
 const original=globalThis.fetch;let calls=[];
 globalThis.fetch=async(url,options={})=>{calls.push({url:String(url),options});if(!options.method)return Response.json({success:true,result:[]});if(String(url).includes("/workers/routes"))return Response.json({success:true,result:{id:"route",pattern:"*.example.org/*",script:"saa-domain-router"}});return Response.json({success:true,result:{id:"dns",name:"*.example.org",content:"router.workers.dev",proxied:true}});};
 try{const result=await bootstrapRouter({CF_API_TOKEN:"token",CF_ZONE_ID:"zone",SAA_PARENT_DOMAIN:"example.org",SAA_ROUTER_TARGET:"router.workers.dev"});assert.equal(result.route.pattern,"*.example.org/*");assert.ok(calls.findIndex(x=>x.url.includes("/workers/routes")&&x.options.method==="POST")<calls.findIndex(x=>x.url.includes("/dns_records")&&x.options.method==="POST"));}
 finally{globalThis.fetch=original;}
});
test("serves a no-store control console with restrictive security headers",async()=>{
 const response=await worker.fetch(new Request("https://router.workers.dev/console"),{SAA_ROUTER_TARGET:"router.workers.dev"});
 assert.equal(response.status,200);assert.match(response.headers.get("content-security-policy"),/default-src 'none'/);assert.equal(response.headers.get("cache-control"),"no-store");assert.match(await response.text(),/SAA Domain Control/);
});
test("health endpoint does not require D1 or secrets",async()=>{
 const response=await worker.fetch(new Request("https://router.workers.dev/healthz"),{SAA_ROUTER_TARGET:"router.workers.dev"});
 assert.equal(response.status,200);assert.deepEqual(await response.json(),{status:"ok",service:"saa-domain-router",version:"0.7.0"});
});

test("proxy preserves the public hostname on same-origin redirects",async()=>{
 const original=globalThis.fetch;let outbound;
 globalThis.fetch=async(input)=>{
  outbound=input;
  return new Response(null,{status:302,headers:{location:"https://origin.vercel.app/base/login?next=%2F"}});
 };
 const db={prepare(sql){return {bind(){return {first:async()=>({upstream:"https://origin.vercel.app/base"})}}}}};
 try{
  const response=await worker.fetch(new Request("https://suck.example.org/"),{DB:db,SAA_PARENT_DOMAIN:"example.org"});
  assert.equal(response.status,302);
  assert.equal(response.headers.get("location"),"https://suck.example.org/base/login?next=%2F");
  assert.equal(outbound.headers.get("x-forwarded-host"),"suck.example.org");
  assert.equal(outbound.headers.get("x-forwarded-proto"),"https");
 }finally{globalThis.fetch=original;}
});
test("proxy does not trust caller-supplied forwarding headers",async()=>{
 const original=globalThis.fetch;let outbound;
 globalThis.fetch=async(input)=>{outbound=input;return new Response("ok");};
 const db={prepare(){return {bind(){return {first:async()=>({upstream:"https://origin.vercel.app"})}}}}};
 try{
  await worker.fetch(new Request("https://suck.example.org/",{headers:{"x-forwarded-host":"evil.example","x-forwarded-proto":"http","forwarded":"for=attacker"}}),{DB:db,SAA_PARENT_DOMAIN:"example.org"});
  assert.equal(outbound.headers.get("x-forwarded-host"),"suck.example.org");
  assert.equal(outbound.headers.get("x-forwarded-proto"),"https");
  assert.equal(outbound.headers.get("forwarded"),null);
 }finally{globalThis.fetch=original;}
});

test("project root is proxied instead of showing the admin console",async()=>{
 const original=globalThis.fetch;let outbound;
 globalThis.fetch=async(input)=>{outbound=input;return new Response("project home");};
 const db={prepare(){return {bind(){return {first:async()=>({upstream:"https://origin.vercel.app"})}}}}};
 try{
  const response=await worker.fetch(new Request("https://suck.example.org/"),{DB:db,SAA_PARENT_DOMAIN:"example.org",SAA_ROUTER_TARGET:"router.workers.dev"});
  assert.equal(await response.text(),"project home");
  assert.equal(new URL(outbound.url).hostname,"origin.vercel.app");
 }finally{globalThis.fetch=original;}
});
test("management API is not exposed on project hostnames",async()=>{
 const response=await worker.fetch(new Request("https://suck.example.org/v1/hostnames"),{SAA_PARENT_DOMAIN:"example.org",SAA_ROUTER_TARGET:"router.workers.dev"});
 assert.equal(response.status,502);
});
test("admin console and API are scoped to the router workers.dev host",async()=>{
 const response=await worker.fetch(new Request("https://router.workers.dev/console"),{SAA_ROUTER_TARGET:"router.workers.dev"});
 assert.equal(response.status,200);
 assert.match(await response.text(),/SAA Domain Control/);
});
