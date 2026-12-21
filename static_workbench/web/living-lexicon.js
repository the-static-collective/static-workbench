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
      "changes",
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
 const a=new Map(current.map(x=>[x.path,x.sha256+':'+x.size])),b=new Map(previous.map(x=>[x.path,x.sha256+':'+x.size]));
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
 return {schema:value.schema,status:'complete',request:value.request,engine:value.engine,completedAt:value.completedAt,scope:value.scope,exclude:[...value.exclude],manifest,...(value.goal?{goal:collectionGoal(value.goal.id)}:{}),...(value.reasoning?{reasoning:readReasoning(value.reasoning)}:{})};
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

  if(steps.includes('compare')){
   const previousManifest=baseline?baseline.manifest:await manifest(b);
   output.comparison=compareManifests(output.manifest,previousManifest);
   output.referenceReceipt=baseline||{schema:'static.human-terminal-receipt/v1',status:'complete',engine:ENGINE,request:'Reference folder for: '+plan.raw.slice(0,4000),scope,exclude,completedAt:new Date().toISOString(),manifest:previousManifest};
  }
  check();
  output.receipt={schema:'static.human-terminal-receipt/v1',status:'complete',engine:ENGINE,request:plan.raw,scope,exclude,steps,selection:stats,completedAt:new Date().toISOString(),baseline:baseline?{engine:baseline.engine,completedAt:baseline.completedAt}:null,manifest:output.manifest};
 }
 return output;
}



const COLLECTION_GOALS=Object.freeze({
 'verify-backup':{label:'Verify a backup',done:'Every reference path has matching size and fingerprint in the current collection; extra files are allowed. Review folder coverage and unresolved differences.',policy:'MISSING_THEN_CHANGED'},
 'review-changes':{label:'Review collection changes',done:'Review added, missing and changed paths, and record whether the changes are understood. No file modification is implied.',policy:'CHANGED_THEN_MISSING'},
 'find-duplicates':{label:'Find duplicate files',done:'Identify matching-size/fingerprint groups and review the groups and selection scope. No copies are removed.',policy:'DUPLICATE_GROUPS'}
});
function collectionGoal(id='verify-backup'){
 const goal=Object.hasOwn(COLLECTION_GOALS,id)?COLLECTION_GOALS[id]:null;if(!goal)throw Error('Unknown collection goal.');
 return {schema:'static.collection-goal/v1',id,...goal};
}
function inferGoal(raw){return /\bbackup|back-up\b/i.test(raw)?'verify-backup':/\bduplicates?\b/i.test(raw)&&!/\bcompare|changed|missing\b/i.test(raw)?'find-duplicates':'review-changes';}
function cleanCollectionReceipt(value){
 const r=readReceipt(value);delete r.reasoning;delete r.goal;
 r.manifest.sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);return r;
}
function collectionWorksheet(currentValue,previousValue,id='verify-backup'){
 const goal=collectionGoal(id),current=cleanCollectionReceipt(currentValue);
 const previous=previousValue?cleanCollectionReceipt(previousValue):null;
 if(goal.id!=='find-duplicates'&&!previous)throw Error('This goal needs a reference receipt.');
 if(previous&&(current.scope!==previous.scope||JSON.stringify([...current.exclude].sort())!==JSON.stringify([...previous.exclude].sort())))throw Error('Worksheet scope and exclusions must match.');
 const comparison=previous?compareManifests(current.manifest,previous.manifest):null;
 const byContent=new Map();
 for(const row of current.manifest){const key=row.size+':'+row.sha256,group=byContent.get(key)||[];group.push(row.path);byContent.set(key,group);}
 const duplicates=[...byContent.values()].filter(g=>g.length>1);
 const counts=comparison?Object.fromEntries(Object.entries(comparison).map(([k,v])=>[k,v.length])):null;
 const templates=goal.id==='verify-backup'?
 [['scope','Confirm the current and reference selections cover the intended collections.'],['missing','Investigate every missing reference path.'],['changed','Investigate every changed fingerprint.'],['recoverability','Record any separate restore/readability checks; manifest matching alone does not prove recoverability.']]:
 goal.id==='review-changes'?
 [['scope','Confirm the selections and exclusions.'],['changed','Review changed content.'],['missing','Review missing paths.'],['added','Review additions.']]:
 [['scope','Confirm the selection and exclusions.'],['groups','Review all matching-size/fingerprint groups.'],['disposition','Record intended follow-up; no deletion is performed.']];
 return {
  schema:'static.collection-worksheet/v1',goal,current,previous,
  assessment:{basis:'SUPPLIED_MANIFESTS_AND_SELF_RECORDED_REVIEW',counts,duplicateGroups:duplicates.length,manifestCriteriaMet:goal.id==='verify-backup'?counts.missingFromPrimary===0&&counts.changed===0:true},
  checks:templates.map(([id,label])=>({id,label,reviewed:false,note:''})),
  comparison,duplicates,independentlyVerified:false
 };
}
function readWorksheet(value){
 if(typeof value==='string'){if(value.length>32*1024*1024)throw Error('Worksheet exceeds 32 MiB.');value=JSON.parse(value);}
 if(!value||value.schema!=='static.collection-worksheet/v1'||!value.goal||!Array.isArray(value.checks))throw Error('Invalid collection worksheet.');
 const fresh=collectionWorksheet(value.current,value.previous,value.goal.id);
 if(value.checks.length!==fresh.checks.length)throw Error('Worksheet check list differs from its goal.');
 const saved=new Map();
 for(const check of value.checks){
  if(!check||saved.has(check.id)||typeof check.reviewed!=='boolean'||typeof check.note!=='string'||check.note.length>1000)throw Error('Invalid worksheet review.');
  saved.set(check.id,check);
 }
 fresh.checks=fresh.checks.map(check=>{
  const record=saved.get(check.id);if(!record)throw Error('Unknown worksheet check.');
  return {...check,reviewed:record.reviewed,note:record.note};
 });
 return fresh;
}
// BEGIN GENERATED WORKSHEET NEXT RULE
function classifyWorksheetNext(r){
 if (r["scope_reviewed"] === false) return "confirm_scope";
 if (r["backup_missing"] === true) return "investigate_missing";
 if (r["backup_changed"] === true) return "investigate_changed";
 if (r["review_remaining"] === true) return "review_next";
 return "save_worksheet";
}
// END GENERATED WORKSHEET NEXT RULE
function worksheetReview(w){
 const reviewed=w.checks.filter(c=>c.reviewed).length, pending=w.checks.find(c=>!c.reviewed);
 const backup=w.goal.id==='verify-backup', missing=w.comparison?.missingFromPrimary||[], changed=w.comparison?.changed||[];
 const kind=classifyWorksheetNext({scope_reviewed:w.checks.find(c=>c.id==='scope')?.reviewed===true,
  backup_missing:backup&&missing.length>0,backup_changed:backup&&changed.length>0,review_remaining:!!pending});
 let nextAction={kind,checkId:null,text:'Download the worksheet to keep a record of this review.'};
 if(kind==='confirm_scope')nextAction={kind,checkId:'scope',text:'Confirm these folders and exclusions cover what you meant to check.'};
 if(kind==='investigate_missing')nextAction={kind,checkId:'missing',text:'Start with a missing reference file: '+missing[0]+' ('+missing.length+' missing). Recheck the backup after resolving it.'};
 if(kind==='investigate_changed')nextAction={kind,checkId:'changed',text:'Compare the backup copy with the reference for '+changed[0]+' ('+changed.length+' changed). Recheck after resolving it.'};
 if(kind==='review_next')nextAction={kind,checkId:pending.id,text:pending.label};
 return {reviewed,total:w.checks.length,manifestCriteriaMet:w.assessment.manifestCriteriaMet,
  recordedCriteriaSatisfied:w.assessment.manifestCriteriaMet&&reviewed===w.checks.length,independentlyVerified:false,nextAction};
}
function worksheetStatus(value){return worksheetReview(readWorksheet(value));}
function worksheetSpec(value,contractId){
 const w=readWorksheet(value),s=worksheetReview(w);
 const counts=w.assessment.counts;
 const summary=counts?'Missing '+counts.missingFromPrimary+', changed '+counts.changed+', added '+counts.onlyInPrimary+'.':'Duplicate groups '+w.assessment.duplicateGroups+'.';
 return {
  schema:'motif.local-work-spec/v1',domain:'generic',goal_contract_id:contractId,
  goal_contract:{completion_statement:w.goal.done},
  allowed_outputs:['checklist','csv_tracker','unsent_message','html_workpage'],
  checklist_items:[w.goal.label,summary,'Next step: '+s.nextAction.text,...w.checks.map(c=>(c.reviewed?'REVIEW RECORDED: ':'TO REVIEW: ')+c.label+(c.note?' Note: '+c.note.slice(0,180):'')),'Manifest criteria '+(s.manifestCriteriaMet?'met':'not met')+'; self-recorded review '+s.reviewed+'/'+s.total+'. No independent verification.'],
  tracking_fields:['kind','path','previous_sha256','current_sha256','reviewed','note'],
  message_subject:'Collection verification worksheet',
  message_draft:'Local collection review only. No message delivery requested.',
  external_delivery_permitted:false,remote_execution_permitted:false,execution_claim:false
 };
}
function worksheetCsv(value){
 const w=readWorksheet(value),left=new Map((w.previous?.manifest||[]).map(r=>[r.path,r.sha256])),right=new Map(w.current.manifest.map(r=>[r.path,r.sha256]));
 const safe=x=>{const s=String(x??'');return '"'+(/^[=+\-@\t\r\n]/.test(s)?"'"+s:s).replaceAll('"','""')+'"';};
 const rows=[];
 if(w.goal.id==='find-duplicates')for(const group of w.duplicates)for(const path of group)rows.push(['duplicate',path,'',right.get(path),'','']);
 else for(const [field,kind] of [['missingFromPrimary','missing'],['changed','changed'],['onlyInPrimary','added']])for(const path of w.comparison[field])rows.push([kind,path,left.get(path)||'',right.get(path)||'','','']);
 return rows.map(row=>row.map(safe).join(',')).join('\r\n')+(rows.length?'\r\n':'');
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
 const goal=collectionGoal(currentValue.goal?.id||'verify-backup');
 if(goal.id==='find-duplicates')throw Error('The duplicate goal uses the deterministic worksheet route.');
 const category=goal.id==='review-changes'?(comparison.changed.length?'changed':comparison.missingFromPrimary.length?'missing':comparison.onlyInPrimary.length?'added':'unchanged'):(comparison.missingFromPrimary.length?'missing':comparison.changed.length?'changed':comparison.onlyInPrimary.length?'added':'unchanged');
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
  assumptions:{policy:goal.id==='review-changes'?'VERIFY_CHANGES_FIRST':'VERIFY_MISSING_CONTENT_FIRST',tieBreak:'LEXICAL_RELATIVE_PATH',probeCosts:'DECLARED_RELATIVE_WEIGHTS_NOT_MEASURED_TIME',hypotheses:'AUTHORED_POSSIBILITIES_NOT_OBSERVATIONS'},
  case:{question:'What should I check first? Original request: '+current.request,goal:goal.done,hypotheses:authored.hypotheses,tests:authored.tests,reports:[]},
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

 const goalSelect=make('select'),goalDescription=make('p');
 for(const [id,item] of Object.entries(COLLECTION_GOALS)){const o=make('option',item.label);o.value=id;goalSelect.append(o);}
 goalSelect.value='verify-backup';
 const exclude=make('input');exclude.type='text';exclude.placeholder='pdf, epub';exclude.maxLength=260;
 const primary=make('input'),reference=make('input'),receiptInput=make('input');
 for(const picker of [primary,reference]){picker.type='file';picker.multiple=true;picker.setAttribute('webkitdirectory','');}
 receiptInput.type='file';receiptInput.accept='.json,application/json';
 const summary=make('p'),preview=make('p'),status=make('p'),active=make('p'),legend=make('div'),out=make('section'),progress=make('progress');
 status.setAttribute('role','status');status.setAttribute('aria-live','polite');out.setAttribute('aria-label','Results');progress.setAttribute('aria-label','Files read');progress.hidden=true;
 const referenceLabel=label('Reference folder',reference),baselineInfo=make('p'),fields=make('fieldset');
 fields.append(label('Goal',goalSelect),goalDescription,label('Scope',scope),label('Exclude extensions (comma separated)',exclude),label('Choose current folder',primary),referenceLabel,label('Open receipt or worksheet',receiptInput),baselineInfo);
 let plan,manual=false,busy=false,result=null,baseline=null,controller=null,showAll=false,importing=false,importTicket=0,reasonBusy=false,reasonBaseline=null,manualGoal=false;
 const exclusions=()=>exclude.value.split(',').map(x=>x.trim().replace(/^\./,'').toLowerCase()).filter(Boolean);
 function refresh(){

  plan=resolve(input.value);
  if(!manualGoal)goalSelect.value=inferGoal(input.value);
  const nextGoal=collectionGoal(goalSelect.value);
  goalDescription.textContent='Done means: '+nextGoal.done;
  if(plan.status==='planned'&&(manualGoal||/\bbackup|back-up\b/i.test(input.value))){
   plan.steps=nextGoal.id==='find-duplicates'?['inventory','hash','duplicates']:['inventory','hash','compare'];
   plan.needs=nextGoal.id==='find-duplicates'?['files']:['files','reference'];
  }
  if(!manual){scope.value=plan.scope;exclude.value=plan.exclude.join(', ');}
  summary.textContent=plan.status==='planned'?'Understood: '+plan.steps.map(x=>'#'+x).join(' → '):plan.reason;
  baselineInfo.textContent=baseline?'Previous receipt: '+baseline.completedAt+' · '+baseline.manifest.length+' files. Imported as an unverified comparison baseline.':'No previous receipt selected.';
  referenceLabel.hidden=!plan.steps.includes('compare')||!!baseline;
  let ready=false;
  try{
   const p=preflight(plan,Array.from(primary.files),Array.from(reference.files),scope.value,{exclude:exclusions(),baseline:nextGoal.id==='find-duplicates'?null:baseline});
   preview.textContent=p.stats.selected+' matching files · '+p.stats.excluded+' excluded · '+p.stats.bytes.toLocaleString()+' bytes in current folder'+(plan.steps.includes('compare')?' · '+p.stats.referenceFiles+' reference files':'');
   ready=true;
  }catch(e){preview.textContent=e.message;}
  run.disabled=busy||reasonBusy||importing||plan.status!=='planned'||!ready||(plan.steps.includes('hash')&&!globalThis.crypto?.subtle);
  if(plan.steps.includes('hash')&&!globalThis.crypto?.subtle)preview.textContent='SHA-256 is unavailable in this browser context.';
  fields.disabled=busy||reasonBusy||importing;reasonButton.disabled=busy||reasonBusy||!result?.receipt||!reasonBaseline||result?.receipt?.goal?.id==='find-duplicates';worksheetButton.disabled=busy||reasonBusy||!result?.worksheet;packetButton.disabled=busy||reasonBusy||!result?.worksheet;cancel.disabled=!busy;clear.disabled=busy||importing||!baseline;
  legend.replaceChildren();
  if(showAll)for(const c of COMMANDS)legend.append(make('p','#'+c.tag+' — '+c.meaning));
 }

 function showReasoning(value,saved=false){
  const note=readReasoning(value),section=make('section');
  section.append(make('h3',saved?'Saved reasoning note (unverified record)':'Suggested next check'),make('p',note.suggestion),make('p',note.explanation));
  const why=make('details');why.append(make('summary','Why this route?'),make('pre',JSON.stringify(value,null,2)));section.append(why);out.append(section);
 }

 function downloadValue(name,contents,type){
  const blob=new Blob([contents],{type});if(blob.size>32*1024*1024)throw Error('Worksheet export exceeds 32 MiB.');
  const url=URL.createObjectURL(blob),a=make('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }
 function showWorksheet(value){
  const section=make('section'),record=make('p'),next=make('p'),nextControl=make('div'),packetArea=make('div'),reviewControls=new Map();
  next.setAttribute('aria-live','polite');
  section.append(make('h3','Verification worksheet'),make('p','Goal: '+value.worksheet.goal.label),make('p',value.worksheet.goal.done),record,next,nextControl);
  function update(){
   const state=worksheetStatus(value.worksheet);
   record.textContent='Manifest criteria '+(state.manifestCriteriaMet?'met':'not met')+' · review recorded '+state.reviewed+'/'+state.total+'. '+(state.recordedCriteriaSatisfied?'Recorded criteria satisfied. ':'')+'Saved review is not independent verification.';
   next.textContent='Next step: '+state.nextAction.text;
   const controls=reviewControls.get(state.nextAction.checkId);
   const investigate=state.nextAction.kind.startsWith('investigate_');
   const target=investigate?controls?.note:controls?.box;
   // Do not replace a focused affordance on note edits; only update it when the action changes.
   const action=state.nextAction.kind+':'+state.nextAction.checkId;
   if(nextControl.action!==action){
    nextControl.action=action;nextControl.replaceChildren();
    if(target)nextControl.append(button(investigate?'Go to review notes':'Go to this check',()=>target.focus()));
   }
   delete value.workpacket;packetArea.replaceChildren();
  }
  for(const item of value.worksheet.checks){
   const box=make('input');box.type='checkbox';box.checked=item.reviewed;
   const note=make('textarea');note.value=item.note;note.maxLength=1000;note.placeholder='Evidence or follow-up note';
   box.addEventListener('change',()=>{item.reviewed=box.checked;update();});
   note.addEventListener('input',()=>{item.note=note.value;update();});
   reviewControls.set(item.id,{box,note});
   section.append(label(item.label,box),label('Review note',note));
  }
  const prepared=value.workpacket;update();value.workpacket=prepared;
  if(value.workpacket)for(const artifact of value.workpacket.artifacts)packetArea.append(button('Download '+artifact.kind,()=>downloadValue(artifact.file_name,artifact.content,artifact.mime)));
  section.append(packetArea);out.append(section);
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
  if(value.worksheet)showWorksheet(value);
  if(value.reasoning)showReasoning(value.reasoning);
  const raw=make('details'),pre=make('pre',JSON.stringify(value,null,2));raw.append(make('summary','Inspect JSON'),pre);out.append(raw);
 }
 const run=button('Run locally',async()=>{
  const snapshot=JSON.parse(JSON.stringify(plan)),chosen=scope.value,excluded=exclusions(),goal=collectionGoal(goalSelect.value),saved=goal.id==='find-duplicates'?null:baseline;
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
   if(result.receipt){
    result.receipt.goal=goal;
    const prior=saved||result.referenceReceipt||null;reasonBaseline=prior;
    if(goal.id==='find-duplicates'||prior)result.worksheet=collectionWorksheet(result.receipt,prior,goal.id);
   }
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

 const worksheetButton=button('Download worksheet',()=>{
  if(!result?.worksheet)return;
  try{downloadValue('human-terminal-worksheet.json',JSON.stringify(readWorksheet(result.worksheet),null,2),'application/json');}
  catch(e){status.textContent=e.message;}
 });worksheetButton.disabled=true;
 const packetButton=button('Prepare verification files locally',async()=>{
  const snapshot=result;if(!snapshot?.worksheet||reasonBusy)return;
  const requestWorksheet=JSON.stringify(readWorksheet(snapshot.worksheet));
  reasonBusy=true;refresh();
  try{
   if(!['http:','https:'].includes(globalThis.location?.protocol)||!['localhost','127.0.0.1','[::1]'].includes(globalThis.location?.hostname))throw Error('Printable verification files use the configured Workbench host. The worksheet JSON remains available offline.');
   const boot=await fetch('/api/bootstrap',{credentials:'same-origin',redirect:'error'});
   if(!boot.ok)throw Error('Workbench host unavailable.');
   const session=await boot.json();
   const response=await fetch('/api/human-terminal/workpacket',{method:'POST',credentials:'same-origin',redirect:'error',headers:{'Content-Type':'application/json','x-workbench-session':session.session_token},body:'{"worksheet":'+requestWorksheet+'}'});
   if(!response.ok)throw Error('Verification renderer unavailable. Configure the pinned work-packet donor; worksheet JSON remains usable.');
   const packet=await response.json();
   if(packet.schema!=='static.collection-workpacket/v1'||!Array.isArray(packet.artifacts)||packet.artifacts.length!==3||packet.artifacts.some(a=>!['checklist','csv_tracker','html_workpage'].includes(a.kind)||typeof a.content!=='string'||typeof a.file_name!=='string'||!/^[a-z0-9._-]+$/.test(a.file_name)||!['text/plain;charset=utf-8','text/csv;charset=utf-8','text/html;charset=utf-8'].includes(a.mime)))throw Error('Invalid verification work packet.');
   if(result!==snapshot)return;
   if(JSON.stringify(readWorksheet(snapshot.worksheet))!==requestWorksheet)throw Error('Review changed while rendering. Prepare the files again.');
   snapshot.workpacket=packet;render(snapshot);status.textContent='Verification files prepared locally. Choose a file to download.';
  }catch(e){status.textContent=e.message||String(e);}
  finally{reasonBusy=false;refresh();}
 });packetButton.disabled=true;

 const clear=button('Clear previous receipt',()=>{baseline=null;receiptInput.value='';refresh();});
 receiptInput.addEventListener('change',async()=>{
  const ticket=++importTicket,file=receiptInput.files[0];if(!file)return;
  baseline=null;importing=true;refresh();
  try{
   if(file.size>32*1024*1024)throw Error('Receipt or worksheet exceeds 32 MiB.');

   const text=await file.text(),parsed=JSON.parse(text);
   if(parsed?.schema==='static.collection-worksheet/v1'){
    const worksheet=readWorksheet(parsed);if(ticket!==importTicket)return;
    baseline=worksheet.previous;reasonBaseline=baseline;manual=true;manualGoal=true;goalSelect.value=worksheet.goal.id;
    scope.value=worksheet.current.scope;exclude.value=worksheet.current.exclude.join(', ');
    input.value=worksheet.goal.id==='find-duplicates'?'find duplicates':'compare files';
    result={receipt:{...worksheet.current,goal:worksheet.goal},inventory:worksheet.current.manifest,selection:{excluded:0},comparison:worksheet.comparison,duplicates:worksheet.goal.id==='find-duplicates'?worksheet.duplicates:undefined,worksheet};
    render(result);download.disabled=false;
    status.textContent='Saved worksheet reopened. Reviews are recorded claims; select files and run again for a fresh observation.';
    return;
   }
   const loaded=readReceipt(parsed);if(ticket!==importTicket)return;
   manualGoal=true;goalSelect.value=loaded.goal?.id==='review-changes'?'review-changes':'verify-backup';
   if(loaded.reasoning)showReasoning(loaded.reasoning,true);
   baseline=loaded;scope.value=loaded.scope;exclude.value=loaded.exclude.join(', ');manual=true;
   input.value='find duplicates and compare';status.textContent='Previous inventory opened. Choose the current folder, then Run locally.';
  }catch(e){status.textContent='Could not open receipt: '+e.message;}
  finally{if(ticket===importTicket){importing=false;refresh();}}
 });
 host.className='card terminal-compose';
 host.replaceChildren(make('h2','Living Lexicon'),make('p','Choose files locally, inspect the plan, then run. Save a receipt to compare on your next visit.'),summary,fields,preview,run,cancel,download,worksheetButton,packetButton,reasonButton,make('p','Reasoning priority: verify potentially missing content first, then changes, then additions. Uses local Workbench and its configured JAR-VIS checkout.'),clear,button("What's possible?",()=>{showAll=!showAll;refresh();}),legend,active,progress,status,out);
 goalSelect.addEventListener('change',()=>{manualGoal=true;refresh();});
 input.maxLength=4096;input.addEventListener('input',()=>{manual=false;manualGoal=false;refresh();});
 for(const el of [scope,exclude])el.addEventListener('change',()=>{manual=true;refresh();});
 exclude.addEventListener('input',()=>{manual=true;refresh();});
 primary.addEventListener('change',refresh);reference.addEventListener('change',refresh);refresh();
}
const api={commands:COMMANDS,infer:resolve,selectFiles,preflight,execute,readReceipt,compareManifests,reasoningCase,readReasoning,collectionGoal,inferGoal,collectionWorksheet,readWorksheet,worksheetStatus,worksheetSpec,worksheetCsv,mount};
if(typeof module!=='undefined'&&module.exports)module.exports=api;
if(typeof window!=='undefined')window.LivingLexicon=api;
})();
