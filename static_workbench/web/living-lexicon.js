'use strict';
(function(){
const COMMANDS = [
  {
    "tag": "inventory",
    "aliases": [
      "inventory",
      "list",
      "catalog",
      "catalogue",
      "scan",
      "inspect"
    ],
    "meaning": "List relative paths of selected files",
    "needs": [
      "files"
    ],
    "deps": [],
    "produces": "inventory"
  },
  {
    "tag": "count",
    "aliases": [
      "count",
      "how many",
      "number of"
    ],
    "meaning": "Count matching files, not unique titles",
    "needs": [
      "files"
    ],
    "deps": [
      "inventory"
    ],
    "produces": "count"
  },
  {
    "tag": "hash",
    "aliases": [
      "hash",
      "hashes",
      "hashing",
      "sha256",
      "sha-256",
      "checksum",
      "fingerprint",
      "manifest"
    ],
    "meaning": "Generate SHA-256 content fingerprints",
    "needs": [
      "files"
    ],
    "deps": [
      "inventory"
    ],
    "produces": "manifest"
  },
  {
    "tag": "duplicates",
    "aliases": [
      "duplicate",
      "duplicates",
      "identical files",
      "same bytes"
    ],
    "meaning": "Find byte-identical files without deleting them",
    "needs": [
      "files"
    ],
    "deps": [
      "hash"
    ],
    "produces": "duplicates"
  },
  {
    "tag": "compare",
    "aliases": [
      "compare",
      "comparison",
      "diff",
      "differences",
      "missing",
      "changed",
      "verify"
    ],
    "meaning": "Compare paths and fingerprints against a second folder",
    "needs": [
      "files",
      "reference"
    ],
    "deps": [
      "hash"
    ],
    "produces": "comparison"
  },
  {
    "tag": "help",
    "aliases": [
      "help",
      "commands",
      "what can i do"
    ],
    "meaning": "Explain the available command vocabulary",
    "needs": [],
    "deps": [],
    "produces": "legend",
    "interface": true
  },
  {
    "tag": "available",
    "aliases": [
      "available",
      "what is available"
    ],
    "meaning": "Show currently usable commands and prerequisites",
    "needs": [],
    "deps": [],
    "produces": "legend",
    "interface": true
  },
  {
    "tag": "clarify",
    "aliases": [
      "clarify",
      "rephrase"
    ],
    "meaning": "Revise the request without losing the original",
    "needs": [],
    "deps": [],
    "produces": "revised intention",
    "interface": true
  },
  {
    "tag": "why",
    "aliases": [
      "why",
      "recipe"
    ],
    "meaning": "Explain the proposed operation sequence",
    "needs": [],
    "deps": [],
    "produces": "plan",
    "interface": true
  }
];
function infer(raw,commands){
 const q=String(raw).trim(),matches=[];
 for(const c of commands){
  const aliases=[...new Set([c.tag,...c.aliases])].sort((a,b)=>b.length-a.length);
  const pattern=new RegExp("(^|[^\\w-])(#?(?:"+aliases.map(a=>a.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("|")+"))(?![\\w-])","i");
  const hit=pattern.exec(q);if(hit)matches.push({tag:c.tag,matched:hit[2],at:hit.index+hit[1].length});
 }
 matches.sort((a,b)=>a.at-b.at);
 const tags=matches.map(m=>m.tag), goals=tags.filter(t=>!commands.find(c=>c.tag===t).interface), steps=[];
 function visit(tag){const c=commands.find(c=>c.tag===tag);for(const d of c.deps)visit(d);if(!steps.includes(tag))steps.push(tag);}
 goals.forEach(visit);
 const scope=/\b(books?|ebooks?|library|epub)\b/i.test(q)?"books":"files";
 const explain=/^\s*(what (is|are|does|do)|how (does|do i)|explain|define|tell me about|why)\b/i.test(q);
 let status="planned",reason="";
 if(tags.includes("clarify")){status="clarify";reason="Clarification requested.";}
 else if(tags.includes("help")||tags.includes("available")||tags.includes("why")||explain){status="help";reason="Explanation only; nothing will run.";}
 else if(/\b(delete|remove|erase|wipe|rename|move|overwrite|replace|upload|publish|send|deploy|install|sync|organize|organise|fix|repair|merge|copy|email|share|transmit|not|never|don['’]t|without|except|unless|instead|or|versus)\b/i.test(q)){status="clarify";reason="A change, negation or alternative needs clarification; no inferred execution.";}
 else if(!goals.length){status="clarify";reason="No matching native command yet. Try a different wording or explore the vocabulary.";}
 return {raw:q,matches,goals,steps,scope,status,reason,needs:steps.includes("compare")?["files","reference"]:steps.length?["files"]:[]};
}

function selectFiles(files,scope){
 const out=[],seen=new Set(),extensions=/\.(pdf|epub|mobi|azw3|djvu|txt|md|html?)$/i;
 for(const f of files){const raw=f.webkitRelativePath||f.name;const path=f.webkitRelativePath?raw.split("/").slice(1).join("/"):raw;if(!path||path.split("/").some(p=>p===".."||p==="."||!p))throw new Error("Invalid relative path");if(scope==="books"&&!extensions.test(path))continue;if(seen.has(path))throw new Error("Duplicate relative path: "+path);seen.add(path);out.push({path,file:f,size:f.size});}
 if(out.length>5000)throw new Error("Choose at most 5,000 matching files per collection.");
 return out.sort((a,b)=>a.path.localeCompare(b.path));
}

async function execute(plan,primary,reference,scope,digest){
 if(plan.status!=="planned")throw new Error("Clarify or request help before running.");
 if(!primary.length||plan.steps.includes("compare")&&!reference.length)throw new Error("Select the required collection(s).");
 const a=selectFiles(primary,scope),b=plan.steps.includes("compare")?selectFiles(reference,scope):[];
 const output={scope,steps:plan.steps,inventory:a.map(x=>({path:x.path,size:x.size}))};
 if(plan.steps.includes("count"))output.count=a.length;
 if(plan.steps.includes("hash")){
  const both=[...a,...b];if(both.some(x=>x.size>32*1024*1024)||both.reduce((n,x)=>n+x.size,0)>256*1024*1024)throw new Error("Hashing limit: 32 MiB per file, 256 MiB total. Choose a smaller collection or use the Python CLI.");
  async function manifest(items){const rows=[];for(const item of items)rows.push({path:item.path,size:item.size,sha256:await digest(item.file)});return rows;}
  output.manifest=await manifest(a);
  if(plan.steps.includes("duplicates")){const groups=new Map();for(const x of output.manifest){const g=groups.get(x.sha256)||[];g.push(x.path);groups.set(x.sha256,g);}output.duplicates=[...groups.values()].filter(g=>g.length>1);}
  if(plan.steps.includes("compare")){const other=await manifest(b),left=new Map(output.manifest.map(x=>[x.path,x.sha256])),right=new Map(other.map(x=>[x.path,x.sha256]));output.comparison={missingFromPrimary:[...right.keys()].filter(k=>!left.has(k)),onlyInPrimary:[...left.keys()].filter(k=>!right.has(k)),changed:[...left.keys()].filter(k=>right.has(k)&&left.get(k)!==right.get(k)),unchanged:[...left.keys()].filter(k=>right.get(k)===left.get(k))};}
 }
 return output;
}

function mount(host,input){
 const make=(tag,label)=>{const node=document.createElement(tag);if(label)node.textContent=label;return node;};
 const button=(label,handler)=>{const b=make("button",label);b.type="button";b.className="quiet-button";b.addEventListener("click",handler);return b;};
 const heading=make("h2","Living Lexicon"),summary=make("p"),legend=make("div"),scope=make("select"),primary=make("input"),reference=make("input"),referenceLabel=make("label","Reference folder"),out=make("pre"),status=make("p");
 host.className="card terminal-compose";host.replaceChildren(heading,make("p","Type naturally. Command words become suggestions. Files remain on this device."),summary,legend);
 for(const [value,label] of [["files","All files"],["books","Book-like extensions"]]){const o=make("option",label);o.value=value;scope.append(o);}
 function setupPicker(p){p.type="file";p.multiple=true;p.setAttribute("webkitdirectory","");}
 setupPicker(primary);setupPicker(reference);const sourceLabel=make("label","Choose folder");sourceLabel.append(primary);referenceLabel.append(reference);
 const scopeLabel=make("label","Scope");scopeLabel.append(scope);
 let plan,manualScope=false,showAll=false,busy=false,result=null;
 function refresh(){plan=infer(input.value,COMMANDS);if(!manualScope)scope.value=plan.scope;summary.textContent=plan.status==="planned"?"Proposed: "+plan.steps.map(t=>"#"+t).join(" → "):plan.reason;
  legend.replaceChildren();const visible=showAll||plan.status==="help"&&!plan.goals.length?COMMANDS:COMMANDS.filter(c=>plan.matches.some(m=>m.tag===c.tag)||plan.steps.includes(c.tag));
  for(const c of visible){const item=make("p");item.append(make("strong","#"+c.tag+" — "),document.createTextNode(c.meaning+" · "+(c.interface?"interface":(c.needs.includes("reference")&&!reference.files.length?"needs reference folder":!primary.files.length?"choose files":c.deps.includes("hash")&&!globalThis.crypto?.subtle?"SHA-256 unavailable":"local read-only"))));legend.append(item);}
  referenceLabel.hidden=!plan.steps.includes("compare");run.disabled=busy||plan.status!=="planned"||!primary.files.length||(plan.steps.includes("compare")&&!reference.files.length)||(plan.steps.includes("hash")&&!globalThis.crypto?.subtle);
 }
 const run=button("Run locally",async()=>{const snapshot=plan,chosen=scope.value;busy=true;result=null;download.disabled=true;out.textContent="";status.textContent="Reading selected files…";refresh();try{result=await execute(snapshot,Array.from(primary.files),Array.from(reference.files),chosen,async file=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",await file.arrayBuffer())),v=>v.toString(16).padStart(2,"0")).join(""));out.textContent=JSON.stringify(result,null,2);status.textContent="Finished locally. No source files changed.";download.disabled=false;}catch(e){status.textContent=e.message||String(e);}finally{busy=false;refresh();}});
 const download=button("Download result",()=>{if(!result)return;const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:"application/json"}));const a=make("a");a.href=url;a.download="human-terminal-result.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});download.disabled=true;
 const actions=make("div");actions.className="terminal-actions";actions.append(button("What's possible?",()=>{showAll=!showAll;refresh();}),button("Clarify further",()=>{status.textContent="Revise the request above; nothing runs until you choose Run locally.";input.focus();}),run,download);
 host.append(scopeLabel,sourceLabel,referenceLabel,actions,status,out);
 input.addEventListener("input",()=>{manualScope=false;refresh();});scope.addEventListener("change",()=>{manualScope=true;refresh();});primary.addEventListener("change",refresh);reference.addEventListener("change",refresh);refresh();
}
const api={commands:COMMANDS,infer:raw=>infer(raw,COMMANDS),selectFiles,execute,mount};
if(typeof module!=='undefined'&&module.exports)module.exports=api;
if(typeof window!=='undefined')window.LivingLexicon=api;
})();
