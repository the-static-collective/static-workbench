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


const ENGINE = 'human-terminal-return/1';
const RECEIPT_LIMIT = 16 * 1024 * 1024;
function resolve(raw) {
 const text=String(raw), hit=/\s+except\s+((?:\.?[a-z0-9]+s?)(?:\s*,\s*\.?[a-z0-9]+s?)*)\s*$/i.exec(text);
 let intent=text,exclude=[];
 if(hit){
  const allowed=['pdf','epub','mobi','azw3','djvu','txt','md','html','htm'];
  exclude=hit[1].toLowerCase().split(/\s*,\s*/).map(s=>s.replace(/^\./,'').replace(/s$/,''));
  if(exclude.every(s=>allowed.includes(s))) intent=text.slice(0,hit.index);
  else exclude=[];
 }
 const plan=infer(intent,COMMANDS);plan.raw=text.trim();plan.exclude=[...new Set(exclude)].sort();
 if(plan.status==='clarify'&&/\bexcept\b/i.test(text))plan.reason='Which files should be excluded? Use “except PDFs” or edit the request.';
 return plan;
}
function filters(scope,exclude=[]) {
 if(!['files','books'].includes(scope)||!Array.isArray(exclude)||exclude.length>20||exclude.some(x=>typeof x!=='string'||!/^[a-z0-9]{1,12}$/.test(x)))throw Error('Invalid scope or exclusions.');
 return new Set(exclude);
}
function selectFiles(files,scope,exclude=[]) {
 const excluded=filters(scope,exclude),out=[],seen=new Set(),extensions=/\.(pdf|epub|mobi|azw3|djvu|txt|md|html?)$/i;
 for(const f of files){
  const raw=f.webkitRelativePath||f.name,path=f.webkitRelativePath?raw.split('/').slice(1).join('/'):raw;
  if(typeof path!=='string'||path.length>1024||/[\\\u0000-\u001f]/.test(path)||path.split('/').some(p=>p==='..'||p==='.'||!p))throw Error('Invalid relative path.');
  if(!Number.isSafeInteger(f.size)||f.size<0)throw Error('Invalid file size.');
  if(scope==='books'&&!extensions.test(path)||excluded.has(path.split('.').pop().toLowerCase()))continue;
  if(seen.has(path))throw Error('Duplicate relative path: '+path);
  seen.add(path);out.push({path,file:f,size:f.size});
 }
 if(out.length>5000)throw Error('Choose at most 5,000 matching files per collection.');
 return out.sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
}
function preflight(plan,primary,reference,scope,options={}) {
 const exclude=options.exclude||plan.exclude||[],baseline=options.baseline?readReceipt(options.baseline):null;
 filters(scope,exclude);
 if(baseline&&(baseline.scope!==scope||JSON.stringify([...exclude].sort())!==JSON.stringify([...baseline.exclude].sort())))throw Error('Use the same scope and exclusions as the saved receipt.');
 const a=selectFiles(primary,scope,exclude),b=plan.steps.includes('compare')&&!baseline?selectFiles(reference,scope,exclude):[];
 if(!a.length)throw Error('No matching files. Choose a folder or adjust scope and exclusions.');
 if(plan.steps.includes('compare')&&!baseline&&!b.length)throw Error('Choose a matching reference folder or open a receipt.');
 const both=[...a,...b],bytes=both.reduce((n,x)=>n+x.size,0);
 if(plan.steps.includes('hash')&&(both.some(x=>x.size>32*1024*1024)||bytes>256*1024*1024))throw Error('Browser limit: 32 MiB per file and 256 MiB total. Choose a smaller collection; larger collections require the local CLI.');
 return {a,b,baseline,exclude:[...exclude],stats:{selected:a.length,excluded:primary.length-a.length,bytes:a.reduce((n,x)=>n+x.size,0),referenceFiles:baseline?baseline.manifest.length:b.length,referenceExcluded:baseline?0:reference.length-b.length,readBytes:bytes}};
}
function compareManifests(current,previous) {
 const a=new Map(current.map(x=>[x.path,x.sha256])),b=new Map(previous.map(x=>[x.path,x.sha256]));
 return {missingFromPrimary:[...b.keys()].filter(k=>!a.has(k)),onlyInPrimary:[...a.keys()].filter(k=>!b.has(k)),changed:[...a.keys()].filter(k=>b.has(k)&&a.get(k)!==b.get(k)),unchanged:[...a.keys()].filter(k=>b.get(k)===a.get(k))};
}
function readReceipt(value) {
 if(typeof value==='string'){if(value.length>RECEIPT_LIMIT)throw Error('Receipt exceeds 16 MiB.');value=JSON.parse(value);}
 if(!value||value.schema!=='static.human-terminal-receipt/v1'||value.status!=='complete'||typeof value.request!=='string'||value.request.length>4096||typeof value.completedAt!=='string'||!Number.isFinite(Date.parse(value.completedAt))||typeof value.engine!=='string'||value.engine.length>120||!Array.isArray(value.manifest)||value.manifest.length>5000)throw Error('Invalid completed receipt.');
 filters(value.scope,value.exclude);
 const seen=new Set(),manifest=value.manifest.map(row=>{
  if(!row||typeof row.path!=='string'||row.path.length>1024||/[\\\u0000-\u001f]/.test(row.path)||row.path.split('/').some(p=>!p||p==='.'||p==='..')||seen.has(row.path)||!Number.isSafeInteger(row.size)||row.size<0||typeof row.sha256!=='string'||!/^[a-f0-9]{64}$/.test(row.sha256))throw Error('Invalid receipt manifest.');
  seen.add(row.path);return {path:row.path,size:row.size,sha256:row.sha256};
 });
 // Imported data supplies a baseline only, never operations or authority.
 return {schema:value.schema,status:'complete',request:value.request,engine:value.engine,completedAt:value.completedAt,scope:value.scope,exclude:[...value.exclude],manifest,...(value.reasoning?{reasoning:readReasoning(value.reasoning)}:{})};
}
async function execute(plan,primary,reference,scope,digest,options={}) {
 if(plan.status!=='planned')throw Error('Clarify or request help before running.');
 const {a,b,baseline,exclude,stats}=preflight(plan,primary,reference,scope,options);
 const steps=[...plan.steps],output={scope,steps,inventory:a.map(x=>({path:x.path,size:x.size})),selection:stats};
 const check=()=>{if(options.signal?.aborted){const e=Error('Cancelled. No completed receipt was created.');e.name='AbortError';throw e;}};
 check();
 if(steps.includes('count'))output.count=a.length;
 if(steps.includes('hash')){
  let done=0,bytes=0;const total=a.length+b.length;
  async function manifest(items){
   const rows=[];
   for(const item of items){
    check();const sha256=await digest(item.file);check();
    if(typeof sha256!=='string'||!/^[a-f0-9]{64}$/.test(sha256))throw Error('Invalid SHA-256 result.');
    rows.push({path:item.path,size:item.size,sha256});done++;bytes+=item.size;
    options.onProgress?.({done,total,bytes,totalBytes:stats.readBytes});
    if(options.yieldControl)await options.yieldControl();
   }return rows;
  }
  output.manifest=await manifest(a);
  if(steps.includes('duplicates')){
   const groups=new Map();
   for(const row of output.manifest){const key=row.size+':'+row.sha256,group=groups.get(key)||[];group.push(row.path);groups.set(key,group);}
   output.duplicates=[...groups.values()].filter(g=>g.length>1);
  }
  if(steps.includes('compare'))output.comparison=compareManifests(output.manifest,baseline?baseline.manifest:await manifest(b));
  check();
  output.receipt={schema:'static.human-terminal-receipt/v1',status:'complete',engine:ENGINE,request:plan.raw,scope,exclude,steps,selection:stats,completedAt:new Date().toISOString(),baseline:baseline?{engine:baseline.engine,completedAt:baseline.completedAt}:null,manifest:output.manifest};
 }
 return output;
}


const REASONING_SCHEMA='static.human-terminal-reasoning/v1';
const JARVIS_PIN='20f5635d1a77956ff2d8b54398b4c25683a7b920';
const MOTIF_PIN='139b59d22414659d75c7ffebe9e75cbd01c25925';
function reasoningCase(currentValue,previousValue){
 const current=readReceipt(currentValue),previous=readReceipt(previousValue);
 if(current.scope!==previous.scope||JSON.stringify([...current.exclude].sort())!==JSON.stringify([...previous.exclude].sort()))throw Error('Reasoning requires matching scope and exclusions.');
 const sortRows=rows=>[...rows].sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
 delete current.reasoning;delete previous.reasoning;
 current.manifest=sortRows(current.manifest);previous.manifest=sortRows(previous.manifest);
 const comparison=compareManifests(current.manifest,previous.manifest);
 const category=comparison.missingFromPrimary.length?'missing':comparison.changed.length?'changed':comparison.onlyInPrimary.length?'added':'unchanged';
 const focus=({missing:comparison.missingFromPrimary,changed:comparison.changed,added:comparison.onlyInPrimary,unchanged:[]})[category][0]||null;
 const counts=Object.fromEntries(Object.entries(comparison).map(([k,v])=>[k,v.length]));
 const authored={
 missing:{
  hypotheses:[{id:'outside-selection',predictions:{coverage:'no',locate:'no'}},{id:'moved',predictions:{coverage:'yes',locate:'yes'}},{id:'absent',predictions:{coverage:'yes',locate:'no'}}],
  tests:[{id:'coverage',cost:0.05,risk:0},{id:'locate',cost:0.1,risk:0}],
  checks:{coverage:'Confirm that the selected folder and its coverage match the previous collection.',locate:'Look for the missing content under another path in the selected collection.'}
 },
 changed:{
  hypotheses:[{id:'intentional-edit',predictions:{history:'yes',reread:'yes'}},{id:'unexpected-edit',predictions:{history:'no',reread:'yes'}},{id:'stale-record',predictions:{history:'unknown',reread:'no'}}],
  tests:[{id:'history',cost:0.05,risk:0},{id:'reread',cost:0.1,risk:0}],
  checks:{history:'Review the edit or replacement history of the changed file.',reread:'Read the file again to check whether the manifest still describes it.'}
 },
 added:{
  hypotheses:[{id:'expected-addition',predictions:{addition:'yes'}},{id:'unexpected-addition',predictions:{addition:'no'}}],
  tests:[{id:'addition',cost:0.05,risk:0}],
  checks:{addition:'Check whether the added file was intentionally included in this collection.'}
 },
 unchanged:{hypotheses:[{id:'no-recorded-change',predictions:{}}],tests:[],checks:{}}
 }[category];
 return {
  current,previous,comparison,
  facts:{basis:'TWO_USER_SUPPLIED_MANIFESTS_NOT_A_FRESH_FILESYSTEM_VERIFICATION',counts,category,focus},
  assumptions:{policy:'VERIFY_MISSING_CONTENT_FIRST',tieBreak:'LEXICAL_RELATIVE_PATH',probeCosts:'DECLARED_RELATIVE_WEIGHTS_NOT_MEASURED_TIME',hypotheses:'AUTHORED_POSSIBILITIES_NOT_OBSERVATIONS'},
  case:{question:'What should I check first? Original request: '+current.request,goal:'Verify potentially missing collection content first, then changed content, then additions.',hypotheses:authored.hypotheses,tests:authored.tests,reports:[]},
  checks:authored.checks
 };
}
function readReasoning(value){
 if(!value||value.schema!==REASONING_SCHEMA||value.route?.jarvisCommit!==JARVIS_PIN||value.route?.motifCommit!==MOTIF_PIN||value.route?.method!=='ORIGINAL_MOTIF_MAIN_CODE'||value.status!=='complete'||typeof value.suggestion!=='string'||value.suggestion.length>1200||typeof value.explanation!=='string'||value.explanation.length>1800||!Array.isArray(value.receiptDigests)||value.receiptDigests.length!==2||value.receiptDigests.some(x=>typeof x!=='string'||!/^[a-f0-9]{64}$/.test(x))||typeof value.caseDigest!=='string'||!/^[a-f0-9]{64}$/.test(value.caseDigest)||value.externalEffects!==false)throw Error('Invalid reasoning receipt.');
 // Reading a saved annotation does not authenticate the recorded execution.
 return {schema:value.schema,status:'complete',route:{jarvisCommit:JARVIS_PIN,motifCommit:MOTIF_PIN,method:'ORIGINAL_MOTIF_MAIN_CODE'},suggestion:value.suggestion,explanation:value.explanation,receiptDigests:[...value.receiptDigests],caseDigest:value.caseDigest,externalEffects:false};
}

function mount(host,input){
 const make=(tag,text)=>{const el=document.createElement(tag);if(text!==undefined)el.textContent=text;return el;};
 const button=(text,handler)=>{const el=make('button',text);el.type='button';el.className='quiet-button';el.addEventListener('click',handler);return el;};
 const label=(text,el)=>{const l=make('label',text+' ');l.append(el);return l;};
 const scope=make('select');for(const [value,text] of [['files','All files'],['books','Book-like extensions']]){const o=make('option',text);o.value=value;scope.append(o);}
 const exclude=make('input');exclude.type='text';exclude.placeholder='pdf, epub';exclude.maxLength=260;
 const primary=make('input'),reference=make('input'),receiptInput=make('input');
 for(const picker of [primary,reference]){picker.type='file';picker.multiple=true;picker.setAttribute('webkitdirectory','');}
 receiptInput.type='file';receiptInput.accept='.json,application/json';
 const summary=make('p'),preview=make('p'),status=make('p'),active=make('p'),legend=make('div'),out=make('section'),progress=make('progress');
 status.setAttribute('role','status');status.setAttribute('aria-live','polite');out.setAttribute('aria-label','Results');progress.setAttribute('aria-label','Files read');progress.hidden=true;
 const referenceLabel=label('Reference folder',reference),baselineInfo=make('p'),fields=make('fieldset');
 fields.append(label('Scope',scope),label('Exclude extensions (comma separated)',exclude),label('Choose current folder',primary),referenceLabel,label('Open previous receipt',receiptInput),baselineInfo);
 let plan,manual=false,busy=false,result=null,baseline=null,controller=null,showAll=false,importing=false,importTicket=0,reasonBusy=false,reasonBaseline=null;
 const exclusions=()=>exclude.value.split(',').map(x=>x.trim().replace(/^\./,'').toLowerCase()).filter(Boolean);
 function refresh(){
  plan=resolve(input.value);
  if(!manual){scope.value=plan.scope;exclude.value=plan.exclude.join(', ');}
  summary.textContent=plan.status==='planned'?'Understood: '+plan.steps.map(x=>'#'+x).join(' → '):plan.reason;
  baselineInfo.textContent=baseline?'Previous receipt: '+baseline.completedAt+' · '+baseline.manifest.length+' files. Imported as an unverified comparison baseline.':'No previous receipt selected.';
  referenceLabel.hidden=!plan.steps.includes('compare')||!!baseline;
  let ready=false;
  try{
   const p=preflight(plan,Array.from(primary.files),Array.from(reference.files),scope.value,{exclude:exclusions(),baseline});
   preview.textContent=p.stats.selected+' matching files · '+p.stats.excluded+' excluded · '+p.stats.bytes.toLocaleString()+' bytes in current folder'+(plan.steps.includes('compare')?' · '+p.stats.referenceFiles+' reference files':'');
   ready=true;
  }catch(e){preview.textContent=e.message;}
  run.disabled=busy||reasonBusy||importing||plan.status!=='planned'||!ready||(plan.steps.includes('hash')&&!globalThis.crypto?.subtle);
  if(plan.steps.includes('hash')&&!globalThis.crypto?.subtle)preview.textContent='SHA-256 is unavailable in this browser context.';
  fields.disabled=busy||reasonBusy||importing;reasonButton.disabled=busy||reasonBusy||!result?.receipt||!reasonBaseline;cancel.disabled=!busy;clear.disabled=busy||importing||!baseline;
  legend.replaceChildren();
  if(showAll)for(const c of COMMANDS)legend.append(make('p','#'+c.tag+' — '+c.meaning));
 }

 function showReasoning(value,saved=false){
  const note=readReasoning(value),section=make('section');
  section.append(make('h3',saved?'Saved reasoning note (unverified record)':'Suggested next check'),make('p',note.suggestion),make('p',note.explanation));
  const why=make('details');why.append(make('summary','Why this route?'),make('pre',JSON.stringify(value,null,2)));section.append(why);out.append(section);
 }
 function render(value){
  out.replaceChildren(make('h3','Result'));
  out.append(make('p',value.inventory.length+' matching files inspected. '+value.selection.excluded+' files excluded.'));
  if(value.duplicates){
   out.append(make('p',value.duplicates.length?value.duplicates.length+' groups have matching size and SHA-256 fingerprints.':'No matching duplicate groups found in this selection.'));
   out.append(make('p','This compares file content. Different editions or formats may contain the same book without matching.'));
   value.duplicates.forEach((paths,i)=>{const d=make('details'),list=make('ul');d.append(make('summary','Group '+(i+1)+' · '+paths.length+' files'));for(const path of paths)list.append(make('li',path));d.append(list);out.append(d);});
  }
  if(value.comparison)for(const [key,title] of [['onlyInPrimary','Added since reference'],['missingFromPrimary','Missing from current folder'],['changed','Changed at same path'],['unchanged','Unchanged']]){
   const paths=value.comparison[key],d=make('details'),list=make('ul');d.append(make('summary',title+' · '+paths.length));for(const path of paths)list.append(make('li',path));d.append(list);out.append(d);
  }
  if(!value.duplicates&&!value.comparison){const list=make('ul');for(const row of value.inventory)list.append(make('li',row.path+' · '+row.size+' bytes'));out.append(list);}
  if(value.reasoning)showReasoning(value.reasoning);
  const raw=make('details'),pre=make('pre',JSON.stringify(value,null,2));raw.append(make('summary','Inspect JSON'),pre);out.append(raw);
 }
 const run=button('Run locally',async()=>{
  const snapshot=JSON.parse(JSON.stringify(plan)),chosen=scope.value,excluded=exclusions(),saved=baseline;
  const files=Array.from(primary.files),refs=Array.from(reference.files);
  busy=true;reasonBaseline=saved;controller=new AbortController();result=null;download.disabled=true;out.replaceChildren();progress.hidden=false;progress.max=1;progress.value=0;
  active.textContent='Running request: '+snapshot.raw+' · scope '+chosen+' · excluded '+(excluded.join(', ')||'none');
  status.textContent='Reading selected files…';refresh();
  try{
   result=await execute(snapshot,files,refs,chosen,async file=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await file.arrayBuffer())),v=>v.toString(16).padStart(2,'0')).join(''),{
    exclude:excluded,baseline:saved,signal:controller.signal,
    onProgress:p=>{progress.max=p.total;progress.value=p.done;status.textContent=p.done+' / '+p.total+' files · '+p.bytes.toLocaleString()+' bytes read';},
    yieldControl:()=>new Promise(resolve=>setTimeout(resolve,0))
   });
   render(result);status.textContent='Finished locally. Source files unchanged.';download.disabled=false;
  }catch(e){result=null;status.textContent=e.message||String(e);}
  finally{busy=false;controller=null;progress.hidden=true;refresh();}
 });
 const cancel=button('Cancel',()=>{controller?.abort();status.textContent='Cancelling after the current file read…';});
 const download=button('Download receipt / result',()=>{
  if(!result)return;
  const contents=JSON.stringify(result.receipt||result,null,2);
  if(contents.length>RECEIPT_LIMIT){status.textContent='Result exceeds the 16 MiB receipt limit.';return;}
  const url=URL.createObjectURL(new Blob([contents],{type:'application/json'})),a=make('a');a.href=url;a.download=result.receipt?'human-terminal-receipt.json':'human-terminal-result.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 });download.disabled=true;

 const reasonButton=button('Suggest next check locally',async()=>{
  const snapshot=result,previous=reasonBaseline;
  if(!snapshot?.receipt||!previous||reasonBusy)return;
  reasonBusy=true;refresh();
  status.textContent='Running local JAR-VIS / MOTIF comparison reasoning…';
  try{
   if(!['http:','https:'].includes(globalThis.location?.protocol)||!['localhost','127.0.0.1','[::1]'].includes(globalThis.location?.hostname))throw Error('Local reasoning is available when this terminal is opened in Workbench.');
   const boot=await fetch('/api/bootstrap',{credentials:'same-origin',redirect:'error'});
   if(!boot.ok)throw Error('Workbench host unavailable.');
   const session=await boot.json();
   if(typeof session.session_token!=='string')throw Error('Workbench session unavailable.');
   const response=await fetch('/api/human-terminal/reason',{method:'POST',credentials:'same-origin',redirect:'error',headers:{'Content-Type':'application/json','x-workbench-session':session.session_token},body:JSON.stringify({current:snapshot.receipt,previous})});
   if(!response.ok)throw Error('Local reasoning unavailable. Configure the pinned JAR-VIS checkout in Workbench; comparison remains usable.');
   const reasoning=await response.json();readReasoning(reasoning);
   if(result!==snapshot)return;
   snapshot.reasoning=reasoning;snapshot.receipt.reasoning=reasoning;render(snapshot);
   status.textContent='Suggested check ready. No additional file operation was performed.';
  }catch(e){status.textContent=e.message||String(e);}
  finally{reasonBusy=false;refresh();}
 });
 const clear=button('Clear previous receipt',()=>{baseline=null;receiptInput.value='';refresh();});
 receiptInput.addEventListener('change',async()=>{
  const ticket=++importTicket,file=receiptInput.files[0];if(!file)return;
  baseline=null;importing=true;refresh();
  try{
   if(file.size>RECEIPT_LIMIT)throw Error('Receipt exceeds 16 MiB.');
   const loaded=readReceipt(await file.text());if(ticket!==importTicket)return;
   if(loaded.reasoning)showReasoning(loaded.reasoning,true);
   baseline=loaded;scope.value=loaded.scope;exclude.value=loaded.exclude.join(', ');manual=true;
   input.value='find duplicates and compare';status.textContent='Previous inventory opened. Choose the current folder, then Run locally.';
  }catch(e){status.textContent='Could not open receipt: '+e.message;}
  finally{if(ticket===importTicket){importing=false;refresh();}}
 });
 host.className='card terminal-compose';
 host.replaceChildren(make('h2','Living Lexicon'),make('p','Choose files locally, inspect the plan, then run. Save a receipt to compare on your next visit.'),summary,fields,preview,run,cancel,download,reasonButton,make('p','Reasoning priority: verify potentially missing content first, then changes, then additions. Uses local Workbench and its configured JAR-VIS checkout.'),clear,button("What's possible?",()=>{showAll=!showAll;refresh();}),legend,active,progress,status,out);
 input.maxLength=4096;input.addEventListener('input',()=>{manual=false;refresh();});
 for(const el of [scope,exclude])el.addEventListener('change',()=>{manual=true;refresh();});
 exclude.addEventListener('input',()=>{manual=true;refresh();});
 primary.addEventListener('change',refresh);reference.addEventListener('change',refresh);refresh();
}
const api={commands:COMMANDS,infer:resolve,selectFiles,preflight,execute,readReceipt,compareManifests,reasoningCase,readReasoning,mount};
if(typeof module!=='undefined'&&module.exports)module.exports=api;
if(typeof window!=='undefined')window.LivingLexicon=api;
})();
