'use strict';
// Experimental relation learner: no execution, no automatic vocabulary mutation.
// Run: node experiments/y-encounter-001.cjs
// Source: Living Lexicon command vocabulary, loaded from this branch.
function makeField(commands){
 const center="clarify", tags=commands.map(c=>c.tag), rim=tags.filter(t=>t!==center);
 if(!tags.includes(center)||new Set(tags).size!==tags.length)throw Error("Invalid vocabulary");
 const cells=rim.flatMap((a,i)=>rim.slice(i+1).map(b=>[a,b]));
 const receipts=[];
 const words=s=>String(s).toLowerCase().match(/[a-z0-9]+/g)||[];
 const norm=s=>words(s).join(" ");
 function encounter({utterance,context,cue,options}){
  const text=norm(utterance), token=norm(cue), scope=norm(context);
  if(!text||!token||!scope||!(` ${text} `.includes(` ${token} `)))throw Error("Cue must occur in utterance; context required");
  if(!Array.isArray(options)||options.length!==2||options[0]===options[1]||options.some(x=>!rim.includes(x)))throw Error("Two distinct known rim commands required");
  const pair=options.slice().sort(), key=JSON.stringify([scope,token,pair]);
  return {utterance:String(utterance),context:scope,cue:token,options:pair,key};
 }
 function propose(input){
  const e=encounter(input), evidence=receipts.filter(r=>r.key===e.key);
  const choices=[...new Set(evidence.map(r=>r.selected))];
  return {...e,state:choices.length===1?"suggestion":"fork",suggestion:choices.length===1?choices[0]:null,evidence:evidence.map(r=>r.id),conflict:choices.length>1,executionAuthorized:false};
 }
 function confirm(input,selected,{id,kind}={}){
  const e=encounter(input);
  if(!e.options.includes(selected)||typeof id!=="string"||!id.trim()||receipts.some(r=>r.id===id)||!["synthetic","human-confirmed"].includes(kind))throw Error("Invalid or duplicate confirmation");
  const r={...e,id,kind,selected,alternative:e.options.find(x=>x!==selected)};
  receipts.push(r);return {...r,options:r.options.slice()};
 }
 function replay(history){for(const r of history)confirm(r,r.selected,{id:r.id,kind:r.kind});return api;}
 const api={center,rim,cells,propose,confirm,replay,history:()=>JSON.parse(JSON.stringify(receipts))};return api;
}

function experiment(commands){
 const f=makeField(commands), reports=[];
 const assert=(x,m)=>{if(!x)throw Error(m);};
 const pair=["duplicates","compare"];
 const examples=[
  {utterance:"show the same books",context:"one collection",cue:"same",options:pair,selected:"duplicates"},
  {utterance:"show the same books",context:"two collections",cue:"same",options:pair,selected:"compare"},
  {utterance:"check which books are the same",context:"one collection",cue:"same",options:pair,selected:"duplicates"},
  {utterance:"check which books are the same",context:"two collections",cue:"same",options:pair,selected:"compare"}
 ];
 assert(f.cells.length===28,"expected 28 contrasts from source");
 for(let i=0;i<examples.length;i++){
  const e=examples[i],p=f.propose(e);
  reports.push({utterance:e.utterance,context:e.context,before:p.state,suggestion:p.suggestion,expected:e.selected});
  assert(i<2?p.state==="fork":p.suggestion===e.selected,"incorrect scope learning");
  assert(!p.executionAuthorized,"suggestion must not authorize");
  if(i<2)f.confirm(e,e.selected,{id:"synthetic-"+i,kind:"synthetic"});
 }
 const unknown=f.propose({...examples[2],context:"unknown collection"});
 assert(unknown.state==="fork","unseen context must remain open");
 const other=f.propose({...examples[2],options:["duplicates","hash"]});
 assert(other.state==="fork","unseen contrast must remain open");
 f.confirm({...examples[2],utterance:"the same books please"},"compare",{id:"synthetic-conflict",kind:"synthetic"});
 const conflict=f.propose(examples[2]),unaffected=f.propose(examples[3]);
 assert(conflict.state==="fork"&&conflict.conflict,"contradiction must reopen fork");
 assert(unaffected.suggestion==="compare","conflict must remain local");
 const restored=makeField(commands).replay(f.history());
 assert(JSON.stringify(restored.propose(examples[2]))===JSON.stringify(conflict),"replay mismatch");
 let rejected=false;try{f.confirm(examples[2],"delete",{id:"bad",kind:"synthetic"});}catch{rejected=true;}
 assert(rejected,"unknown command must not be admitted");
 return {sourceVocabulary:commands.map(c=>c.tag),rim:f.rim.length,contrasts:f.cells.length,center:f.center,observations:reports,unseenContext:unknown.state,unseenContrast:other.state,conflict:conflict.state,conflictLocal:unaffected.suggestion,replay:"identical",unknownCommand:"rejected",executionAuthorized:false,receipts:f.history(),note:"Synthetic confirmations, not actual user preferences. Context and cue are explicit inputs; no native command execution."};
}

module.exports={makeField,experiment};
if(require.main===module){const {commands}=require('../static_workbench/web/living-lexicon.js');console.log(JSON.stringify(experiment(commands),null,2));}
