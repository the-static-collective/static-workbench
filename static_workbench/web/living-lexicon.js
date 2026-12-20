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
 // This narrow plain-language case means exact duplicates, not image similarity.
 const photoRepeat=/\bsame\s+(?:photos?|pictures?|images?)\b/i.exec(q);
 if(photoRepeat&&/\b(?:twice|two copies|more than once)\b/i.test(q)&&!matches.some(m=>m.tag==="duplicates")){
  matches.push({tag:"duplicates",matched:photoRepeat[0],at:photoRepeat.index});
 }
 matches.sort((a,b)=>a.at-b.at);
 const tags=matches.map(m=>m.tag), goals=tags.filter(t=>!commands.find(c=>c.tag===t).interface), steps=[];
 function visit(tag){const c=commands.find(c=>c.tag===tag);for(const d of c.deps)visit(d);if(!steps.includes(tag))steps.push(tag);}
 goals.forEach(visit);
 const scope=/\b(books?|ebooks?|library|epub)\b/i.test(q)?"books":
  /\b(photos?|pictures?|images?)\b/i.test(q)?"photos":"files";
 const explain=/^\s*(what (is|are|does|do)|how (does|do i)|explain|define|tell me about|why)\b/i.test(q);
 let status="planned",reason="";
 if(tags.includes("clarify")){status="clarify";reason="Clarification requested.";}
 else if(tags.includes("help")||tags.includes("available")||tags.includes("why")||explain){status="help";reason="Explanation only; nothing will run.";}
 else if(/\b(delete|remove|erase|wipe|rename|move|overwrite|replace|upload|publish|send|deploy|install|sync|organize|organise|fix|repair|merge|copy|email|share|transmit|not|never|don['’]t|without|except|unless|instead|or|versus)\b/i.test(q)){status="clarify";reason="A change, negation or alternative needs clarification; no inferred execution.";}
 else if(/\b(?:similar|same-looking|look alike|looks alike|look the same|looks the same|perceptual)\b/i.test(q)){status="clarify";reason="This check only finds exact file copies, not similar-looking pictures.";}
 else if(!goals.length){status="clarify";reason="No matching native command yet. Try a different wording or explore the vocabulary.";}
 return {raw:q,matches,goals,steps,scope,status,reason,needs:steps.includes("compare")?["files","reference"]:steps.length?["files"]:[]};
}

// The same presentation contract is used by Workbench and the portable shell.
function firstResponse(plan,{hasPrimary=false,hasReference=false,digestAvailable=false,busy=false,scope=plan.scope}={}){
 const reply=(next,understood,instruction,label="",safety="")=>({next,understood,instruction,label,safety});
 if(busy)return reply("wait","The selected files are being read.","Wait for the result.");
 if(!plan.raw)return reply("clarify","Tell me what’s happening.","Try: “I think I’ve got the same photos in here twice.”");
 if(plan.status==="help")return reply("help","You’re asking what the terminal can do.","Open What's possible? to see supported local checks. Nothing will run.");
 if(plan.status!=="planned"){
  if(plan.reason.startsWith("This check only"))return reply("clarify",plan.reason,"Do you want to look for exact copies instead?");
  if(plan.reason.startsWith("A change"))return reply("clarify","I won’t act on a change, negation, or choice like that.","What would you like to check without changing any files?");
  return reply("clarify","I don’t have a local check for that wording yet.","What would you like to find out about the files?");
 }
 const targets=scope==="photos"?"photo files":scope==="books"?"book files":"files";
 const labels={inventory:["list the selected files","List files"],count:["count matching files","Count files"],hash:["make file fingerprints","Make fingerprints"],duplicates:["find identical "+targets,"Show identical files"],compare:["compare two folders","Compare folders"]};
 const goals=plan.goals.slice();
 const understood=goals.length===1?"You want to "+labels[goals[0]][0]+".":"You want to "+new Intl.ListFormat("en",{style:"long",type:"conjunction"}).format(goals.map(k=>labels[k][0]))+".";
 const safety="Nothing will be deleted, changed or uploaded.";
 if(plan.steps.includes("hash")&&!digestAvailable)return reply("blocked",understood,"This browser tab can’t fingerprint files. Open Human Terminal in a browser context that supports local fingerprinting.","",safety);
 if(!hasPrimary)return reply("primary",understood,"Choose a folder to check.","Choose a folder",safety);
 if(plan.steps.includes("compare")&&!hasReference)return reply("reference",understood,"Choose the second folder to compare against.","Choose the second folder",safety);
 const label=goals.length===1?labels[goals[0]][1]:"Run local checks";
 return reply("run",understood,"Ready to check the selected files.",label,safety);
}

function selectFiles(files,scope){
 const photos=/\.(jpe?g|png|webp|gif|heic|heif|tiff?|bmp|avif|dng)$/i;
 const out=[],seen=new Set(),extensions=/\.(pdf|epub|mobi|azw3|djvu|txt|md|html?)$/i;
 for(const f of files){const raw=f.webkitRelativePath||f.name;const path=f.webkitRelativePath?raw.split("/").slice(1).join("/"):raw;if(!path||path.split("/").some(p=>p===".."||p==="."||!p))throw new Error("Invalid relative path");if(scope==="books"&&!extensions.test(path)||scope==="photos"&&!photos.test(path))continue;if(seen.has(path))throw new Error("Duplicate relative path: "+path);seen.add(path);out.push({path,file:f,size:f.size});}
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
 const heading=make("h2","Next useful step"),understood=make("p"),instruction=make("p"),safety=make("p"),
       legend=make("div"),scope=make("select"),primary=make("input"),reference=make("input"),
       referenceLabel=make("label","Choose the second folder"),out=make("pre"),status=make("p");
 host.className="card terminal-compose";
 const answer=make("div");answer.setAttribute("aria-live","polite");answer.append(understood,instruction,safety);
 status.setAttribute("role","status");
 host.replaceChildren(heading,answer);
 for(const [value,label] of [["files","All files"],["books","Book-like extensions"],["photos","Common photo-file extensions"]]){
  const o=make("option",label);o.value=value;scope.append(o);
 }
 function setupPicker(p){p.type="file";p.multiple=true;p.setAttribute("webkitdirectory","");}
 setupPicker(primary);setupPicker(reference);const sourceLabel=make("label","Choose a folder");sourceLabel.append(primary);referenceLabel.append(reference);
 const scopeLabel=make("label","Scope");scopeLabel.append(scope);
 let plan,manualScope=false,showAll=false,busy=false,result=null,revision=0;
 const setText=(node,value)=>{if(node.textContent!==value)node.textContent=value;};
 function refresh(){
  plan=infer(input.value,COMMANDS);
  if(!manualScope)scope.value=plan.scope;
  const response=firstResponse(plan,{hasPrimary:!!primary.files.length,hasReference:!!reference.files.length,digestAvailable:!!globalThis.crypto?.subtle,busy,scope:scope.value});
  setText(understood,response.understood);setText(instruction,response.instruction);setText(safety,response.safety);safety.hidden=!response.safety;
  const canChoose=plan.status==="planned"&&response.next!=="blocked"&&!busy;
  sourceLabel.hidden=!canChoose;referenceLabel.hidden=!canChoose||!plan.steps.includes("compare")||!primary.files.length;
  scopeLabel.hidden=!canChoose||!showAll;legend.hidden=!showAll;
  run.hidden=response.next!=="run";run.disabled=response.next!=="run";
  setText(run,response.label||"Run locally");
  legend.replaceChildren();
  if(showAll){
   for(const c of COMMANDS){
    const item=make("p");
    item.append(make("strong","#"+c.tag+" — "),document.createTextNode(c.meaning));
    legend.append(item);
   }
  }
 }
 function changed(){
  revision++;result=null;download.disabled=true;download.hidden=true;
  out.textContent="";out.hidden=true;status.textContent="";refresh();
 }
 const run=button("Run locally",async()=>{
  if(run.disabled||busy)return;
  const snapshot=plan,chosen=scope.value,started=revision;
  busy=true;result=null;download.disabled=true;download.hidden=true;out.textContent="";out.hidden=true;status.textContent="Reading selected files…";refresh();
  try{
   const value=await execute(snapshot,Array.from(primary.files),Array.from(reference.files),chosen,async file=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",await file.arrayBuffer())),v=>v.toString(16).padStart(2,"0")).join(""));
   if(started!==revision){status.textContent="The request changed. Use its next step to run a new check.";return;}
   result=value;out.textContent=JSON.stringify(result,null,2);out.hidden=false;
   status.textContent=result.duplicates?result.duplicates.length+" identical-file group"+(result.duplicates.length===1?"":"s")+". No source files changed.":"Finished locally. No source files changed.";
   download.disabled=false;download.hidden=false;
  }catch(e){status.textContent=started===revision?(e.message||String(e)):"The request changed. Use its next step to run a new check.";}
  finally{busy=false;refresh();}
 });
 const download=button("Download result",()=>{if(!result)return;const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:"application/json"}));const a=make("a");a.href=url;a.download="human-terminal-result.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
 download.disabled=true;download.hidden=true;out.hidden=true;
 const actions=make("div");actions.className="terminal-actions";
 const more=button("What's possible?",()=>{showAll=!showAll;more.setAttribute("aria-expanded",String(showAll));refresh();});
 more.setAttribute("aria-expanded","false");actions.append(run,download,more);
 host.append(sourceLabel,referenceLabel,actions,scopeLabel,legend,status,out);
 input.addEventListener("input",()=>{manualScope=false;changed();});
 scope.addEventListener("change",()=>{manualScope=true;changed();});
 primary.addEventListener("change",changed);reference.addEventListener("change",changed);refresh();
}
const api={commands:COMMANDS,infer:raw=>infer(raw,COMMANDS),firstResponse,selectFiles,execute,mount};
if(typeof module!=='undefined'&&module.exports)module.exports=api;
if(typeof window!=='undefined')window.LivingLexicon=api;
})();
