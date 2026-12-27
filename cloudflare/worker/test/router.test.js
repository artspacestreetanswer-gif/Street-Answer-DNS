import test from "node:test";
import assert from "node:assert/strict";
import { isAllowedHostname, normalizeUpstream } from "../src/index.js";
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
