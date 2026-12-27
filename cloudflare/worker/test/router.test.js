import test from "node:test";
import assert from "node:assert/strict";
import { isAllowedHostname, normalizeUpstream, ensureDnsRecord, removeDnsRecord } from "../src/index.js";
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
test("normalizes secure upstream URLs",()=>{
 assert.equal(normalizeUpstream("https://project.vercel.app/"),"https://project.vercel.app");
 assert.throws(()=>normalizeUpstream("http://project.example"));
 assert.throws(()=>normalizeUpstream("https://user:pass@example.com"));
 assert.throws(()=>normalizeUpstream("https://127.0.0.1"));
 assert.throws(()=>normalizeUpstream("https://localhost"));
});
test("creates a proxied CNAME through Cloudflare DNS API",async()=>{
 const original=globalThis.fetch;let calls=[];
 globalThis.fetch=async(url,options={})=>{
  calls.push({url:String(url),options});
  if(!options.method||options.method==="GET")return Response.json({success:true,result:[]});
  return Response.json({success:true,result:{id:"record-1",content:"router.workers.dev",proxied:true}});
 };
 try{
  const result=await ensureDnsRecord({CF_API_TOKEN:"token",CF_ZONE_ID:"zone",SAA_ROUTER_TARGET:"router.workers.dev"},"suck.example.org");
  assert.equal(result.id,"record-1");
  assert.equal(calls[1].options.method,"POST");
  const payload=JSON.parse(calls[1].options.body);
  assert.equal(payload.type,"CNAME");assert.equal(payload.proxied,true);
  assert.equal(payload.comment,"managed-by:saa-domain-router");
 }finally{globalThis.fetch=original;}
});
test("refuses to overwrite an unmanaged DNS record",async()=>{
 const original=globalThis.fetch;
 globalThis.fetch=async()=>Response.json({success:true,result:[{id:"external",content:"elsewhere.example.net",comment:"owned by someone else"}]});
 try{
  await assert.rejects(()=>ensureDnsRecord({CF_API_TOKEN:"token",CF_ZONE_ID:"zone",SAA_ROUTER_TARGET:"router.workers.dev"},"suck.example.org"),/not managed by SAA/);
 }finally{globalThis.fetch=original;}
});
test("deletes only SAA-managed DNS records",async()=>{
 const original=globalThis.fetch;let calls=[];
 globalThis.fetch=async(url,options={})=>{
  calls.push({url:String(url),options});
  if(!options.method)return Response.json({success:true,result:[{id:"mine",comment:"managed-by:saa-domain-router"}]});
  return Response.json({success:true,result:{id:"mine"}});
 };
 try{
  assert.equal(await removeDnsRecord({CF_API_TOKEN:"token",CF_ZONE_ID:"zone"},"suck.example.org"),true);
  assert.equal(calls[1].options.method,"DELETE");
 }finally{globalThis.fetch=original;}
});
