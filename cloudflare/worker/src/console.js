export const CONSOLE_HTML = String.raw`<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SAA Domain Control</title>
<style>
:root{color-scheme:dark;font:16px system-ui;background:#101318;color:#edf0f4}
*{box-sizing:border-box}body{margin:0 auto;max-width:980px;padding:28px 18px 60px}
header{border-bottom:1px solid #333a45;padding-bottom:18px;margin-bottom:24px}
h1{font-size:26px;margin:0 0 6px}p{color:#aab4c2;line-height:1.5}
section{background:#191f28;border:1px solid #343d49;border-radius:12px;padding:18px;margin:16px 0}
h2{font-size:18px;margin:0 0 14px}
label{display:block;color:#c7d0dc;font-size:13px;margin:12px 0 6px}
input{width:100%;padding:12px;border:1px solid #465160;border-radius:8px;background:#0f141b;color:#fff;font:inherit}
button{border:0;border-radius:8px;padding:11px 15px;background:#dce5f1;color:#111820;font-weight:650;cursor:pointer;margin:12px 8px 0 0}
button.secondary{background:#354252;color:#fff}button.danger{background:#612f35;color:#fff}
button:disabled{opacity:.5;cursor:wait}.row{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.status{padding:10px 12px;border-radius:8px;background:#0e141b;color:#cbd5e1;white-space:pre-wrap;overflow-wrap:anywhere}
table{width:100%;border-collapse:collapse;margin-top:12px}th,td{text-align:left;padding:10px 7px;border-bottom:1px solid #343d49;overflow-wrap:anywhere;font-size:14px}
th{color:#9eacbc;font-weight:600}.muted{font-size:12px;color:#8492a3}
@media(max-width:640px){.row{grid-template-columns:1fr}table,tbody,tr,td{display:block}thead{display:none}tr{border-bottom:1px solid #343d49;padding:8px 0}td{border:0;padding:4px}}
</style></head>
<body>
<header><h1>Street Answer Artspace</h1><p>SAA Domain Control — stable project hostnames and upstream routing.</p></header>
<section><h2>Administrator access</h2>
<label for="token">Admin API token</label><input id="token" type="password" autocomplete="off" placeholder="Paste SAA_ADMIN_TOKEN">
<p class="muted">Token stays in this page's memory only. It is not saved in browser storage.</p>
<button id="connect">Connect and load projects</button>
</section>
<section><h2>Domain infrastructure</h2><p>One-time setup creates the shared wildcard DNS record and Worker route for the configured parent zone.</p>
<button id="bootstrap" class="secondary">Initialize wildcard routing</button>
</section>
<section><h2>Register or update a project</h2>
<div class="row"><div><label for="hostname">Project hostname</label><input id="hostname" placeholder="suck.example.org"></div>
<div><label for="upstream">HTTPS hosting origin</label><input id="upstream" placeholder="https://project.vercel.app"></div></div>
<button id="save">Save hostname</button>
</section>
<section><h2>Registered projects</h2><div id="status" class="status" role="status">Not connected.</div>
<table><thead><tr><th>Hostname</th><th>Upstream</th><th>Status</th><th>Action</th></tr></thead><tbody id="projects"><tr><td colspan="4" class="muted">Connect to load records.</td></tr></tbody></table>
</section>
<script>
(() => {
let token="";
const el=id=>document.getElementById(id);
const status=message=>{el("status").textContent=message};
async function api(path,options={}) {
 const response=await fetch(path,{...options,headers:{"authorization":"Bearer "+token,"content-type":"application/json",...(options.headers||{})}});
 const data=await response.json().catch(()=>({error:"Invalid server response"}));
 if(!response.ok)throw new Error(data.error||"Request failed ("+response.status+")");
 return data;
}
function button(text,kind,handler){
 const b=document.createElement("button");b.textContent=text;b.className=kind||"secondary";b.addEventListener("click",handler);return b;
}
async function load(){
 const data=await api("/v1/hostnames"),body=el("projects");body.replaceChildren();
 if(!data.hostnames.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=4;td.textContent="No project hostnames yet.";tr.append(td);body.append(tr);return;}
 for(const item of data.hostnames){
  const tr=document.createElement("tr");
  for(const value of [item.hostname,item.upstream,item.status]){const td=document.createElement("td");td.textContent=value;tr.append(td);}
  const td=document.createElement("td");td.append(button("Delete","danger",async()=>{
   if(!confirm("Delete "+item.hostname+" routing?"))return;
   try{await api("/v1/hostnames/"+encodeURIComponent(item.hostname),{method:"DELETE"});status("Deleted "+item.hostname);await load();}
   catch(error){status(error.message);}
  }));tr.append(td);body.append(tr);
 }
}
el("connect").addEventListener("click",async()=>{
 token=el("token").value.trim();if(!token){status("Enter the admin token.");return;}
 try{await load();status("Connected. "+el("projects").children.length+" row(s) loaded.");}
 catch(error){token="";status(error.message);}
});
el("bootstrap").addEventListener("click",async()=>{
 try{const data=await api("/v1/bootstrap",{method:"POST"});status("Wildcard routing initialized.\n"+JSON.stringify(data.infrastructure,null,2));}
 catch(error){status(error.message);}
});
el("save").addEventListener("click",async()=>{
 try{
  const data=await api("/v1/hostnames",{method:"POST",body:JSON.stringify({hostname:el("hostname").value,upstream:el("upstream").value})});
  status("Saved "+data.hostname+" → "+data.upstream);await load();
 }catch(error){status(error.message);}
});
})();
</script></body></html>`;
