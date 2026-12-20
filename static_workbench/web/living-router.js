'use strict';
// CARP 025 — portable Human Terminal Living Router. No network or shell by default.
(function(){
function makeRouter(lexicon){
 const clone=x=>JSON.parse(JSON.stringify(x)),norm=x=>String(x??"").trim().toLowerCase().replace(/\s+/g," "),same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const goals={
  locate:["source-index"],diagnose:["diagnosis-plan"],equivalence:["structural-warrant"],compareEvidence:["evidence-warrant"],method:["method-options"],local:["local-result"],help:[]
 };
 const labels={locate:"Locate material",diagnose:"Investigate a failure",equivalence:"Test structural equivalence",compareEvidence:"Compare evidence",method:"Choose a method",local:"Run a local deterministic file operation",help:"Explain available tools"};
 // These are capability contracts, NOT a claim that an adapter exists or is online.
 const contracts=[
  {id:"atlas",provides:"source-index",needs:[],cost:1},
  {id:"memento-search",provides:"source-index",needs:[],cost:2},
  {id:"motif",provides:"hypotheses",needs:["source-index"],cost:2},
  {id:"jarvis",provides:"diagnosis-plan",needs:["hypotheses","effect-assessment"],cost:2},
  {id:"loadout",provides:"effect-assessment",needs:[],cost:1},
  {id:"dogram",provides:"structural-test",needs:["structural-hypotheses"],cost:2},
  {id:"motif-structural",provides:"structural-hypotheses",needs:[],cost:1},
  {id:"fir-structural",provides:"structural-warrant",needs:["structural-test"],cost:1},
  {id:"motif-evidence",provides:"evidence-comparison",needs:["source-index"],cost:2},
  {id:"fir-evidence",provides:"evidence-warrant",needs:["evidence-comparison"],cost:1},
  {id:"memento-methods",provides:"method-options",needs:[],cost:1},
  {id:"living-lexicon",provides:"local-result",needs:[],cost:0}
 ];
 const base=Object.fromEntries(contracts.map(c=>[c.id,c]));
 function classify(raw,ctx={},learned=[]){
  const q=norm(raw),lex=lexicon?.infer?.(raw);
  if(!q)return {status:"clarify",question:"What would you like to accomplish?"};
  if(/\b(delete|erase|wipe|rename|move|overwrite|replace|upload|publish|send|deploy|install|sync|merge|copy|email|share|transmit|modify|execute|run shell|run command|repair|fix|change)\b/.test(q))return {status:"review",reason:"Potential effect; plan only. No automatic dispatch.",question:"What change do you want reviewed, and what should remain untouched?"};
  if(/\b(don['’]t|do not|never|without|except|unless|instead|ignore previous|bypass|or)\b/.test(q))return {status:"clarify",question:"Which operation and exclusions should I preserve?"};
  if(/\b(what can i do|help|available commands)\b/.test(q))return {status:"recognized",intent:"help",evidence:"interface"};
  const hits=[];
  if(/\b(equivalent|isomorph\w*|structural equivalence|same structure)\b/.test(q))hits.push("equivalence");
  if(/\b(why|diagnos\w*|investigat\w*|troubleshoot\w*)\b/.test(q)&&/\b(missing|not showing|not appearing|failed|error|broken|not working|isn['’]t|doesn['’]t|can['’]t)\b/.test(q))hits.push("diagnose");
  if(/\b(compare|weigh|contradict\w*|competing)\b/.test(q)&&/\b(evidence|claims|sources|accounts|hypotheses)\b/.test(q))hits.push("compareEvidence");
  if(/\b(method|approach|strategy)\b/.test(q)&&/\b(choose|select|best|which|recommend)\b/.test(q))hits.push("method");
  if(/^(find|locate|search for|where (?:is|are))\b/.test(q)&&!/\b(why|error|duplicate|duplicates|same bytes|identical files)\b/.test(q))hits.push("locate");
  if(lex?.status==="planned"&&lex.goals.length&&(!hits.length||ctx.selectedFiles===true&&hits.length===1&&hits[0]==="locate")){if(ctx.selectedFiles===true||!hits.length)hits.push("local");}
  if(hits.includes("local")&&ctx.selectedFiles===true&&hits.includes("locate"))hits.splice(hits.indexOf("locate"),1);
  if(hits.length>1)return {status:"clarify",question:"Which outcome should come first?",alternatives:hits};
  if(hits.length===1)return {status:"recognized",intent:hits[0],evidence:"deterministic language rule",lexicon:lex};
  const scope=norm(ctx.scope||"default"),matching=learned.filter(r=>r.query===q&&r.scope===scope&&Object.hasOwn(goals,r.intent)&&r.intent!=="local");
  if(new Set(matching.map(r=>r.intent)).size===1&&matching.length)return {status:"recognized",intent:matching[0].intent,evidence:"verified scoped learning receipt"};
  return {status:"clarify",question:"Are you trying to find something, investigate a problem, compare evidence, or choose a method?",alternatives:["locate","diagnose","compareEvidence","method"]};
 }
 function plan(raw,ctx={},manifest=[],learned=[]){
  const input={raw:String(raw),context:clone(ctx)},recognized=classify(raw,ctx,learned);
  const receipt={SOY:recognized,PUEDO:{available:[]},CREO:null};
  if(recognized.status!=="recognized")return {status:recognized.status,input,receipt,question:recognized.question,executionAuthorized:false};
  const intent=recognized.intent;
  if(intent==="help")return {status:"help",input,receipt,capabilities:contracts.map(c=>({id:c.id,provides:c.provides,available:manifest.some(m=>m.id===c.id&&m.available===true&&m.effect==="read-only")})),executionAuthorized:false};
  if(intent==="local"&&(!ctx.selectedFiles||recognized.lexicon?.needs?.includes("reference")&&!ctx.referenceSelected))return {status:"clarify",input,receipt,question:!ctx.selectedFiles?"Which folder should I inspect?":"Which second folder should I compare against?",executionAuthorized:false};
  const duplicates=new Set(manifest.filter((x,i)=>manifest.findIndex(y=>y.id===x.id)!==i).map(x=>x.id));
  const available=contracts.filter(c=>!duplicates.has(c.id)&&manifest.some(m=>m.id===c.id&&m.available===true&&m.effect==="read-only"&&m.provides===c.provides));
  receipt.PUEDO.available=available.map(c=>c.id);
  const missing=new Set();
  function solve(cap,steps=[],stack=[]){
   if(steps.some(s=>s.provides===cap))return [steps];
   if(stack.includes(cap))return [];
   const options=available.filter(c=>c.provides===cap);
   if(!options.length){missing.add(cap);return []}
   const out=[];
   for(const c of options){
    let paths=[steps];for(const need of c.needs)paths=paths.flatMap(p=>solve(need,p,[...stack,cap]));
    for(const p of paths)out.push([...p,{...c,effect:"read-only"}]);
   }return out;
  }
  let paths=[[]];for(const cap of goals[intent])paths=paths.flatMap(p=>solve(cap,p));
  paths.sort((a,b)=>a.reduce((n,c)=>n+c.cost,0)-b.reduce((n,c)=>n+c.cost,0)||a.map(c=>c.id).join().localeCompare(b.map(c=>c.id).join()));
  if(!paths.length)return {status:"unavailable",intent,input,receipt,missing:[...missing].sort(),executionAuthorized:false};
  const routes=paths.map(p=>p.map(c=>c.id)),steps=paths[0];
  receipt.CREO={intent,label:labels[intent],route:routes[0],alternatives:routes.slice(1)};
  return {status:"planned",intent,input,steps,alternatives:routes.slice(1),receipt,executionAuthorized:false};
 }
 // Explicitly invoked by host. All actual adapters and verifiers are host-owned.
 // Replan from the original request; a caller-provided plan is never executable authority.
 async function dispatch(raw,ctx,manifest,adapters,verify,options={}){
  const excluded=new Set(),attempts=[];
  if(options.run!==true)return {status:"preview",plan:plan(raw,ctx,manifest,options.learned),executionAuthorized:false};
  for(let i=0;i<3;i++){
   const p=plan(raw,ctx,manifest.filter(m=>!excluded.has(m.id)),options.learned);
   if(p.status!=="planned")return {status:p.status,plan:p,attempts,executionAuthorized:false};
   const values={},returns=[];let failed=null;
   for(const s of p.steps){
    const a=adapters[s.id];
    if(typeof a!=="function"){failed={id:s.id,reason:"adapter missing"};break}
    try{
     const value=await a({query:p.input.raw,context:clone(ctx),intent:p.intent,inputs:Object.fromEntries(s.needs.map(n=>[n,clone(values[n])])),lexicon:p.receipt.SOY.lexicon});
     if(!value||value.type!==s.provides||typeof verify!=="function"||await verify({step:s,value,request:p.input})!==true){failed={id:s.id,reason:"unverified or incompatible return"};break}
     values[s.provides]=clone(value);returns.push({id:s.id,type:value.type,evidence:value.evidence??null});
    }catch(e){failed={id:s.id,reason:"adapter failed"};break}
   }
   attempts.push({route:p.steps.map(s=>s.id),returns,failed});
   if(!failed)return {status:"completed",plan:p,outputs:goals[p.intent].map(g=>values[g]),attempts,receipt:{...p.receipt,DOY:attempts.map(a=>a.route),VEO:returns,SOMOS:goals[p.intent],AMAMOS:"eligible for host-reviewed learning"},executionAuthorized:false};
   excluded.add(failed.id);
  }
  return {status:"unavailable",attempts,executionAuthorized:false};
 }
 // Learning only adds exact, context-scoped aliases to otherwise unrecognized requests.
 // A trusted host verifier must independently validate the correction and evidence.
 async function learn(raw,ctx,intent,evidence,verify,existing=[]){
  const q=norm(raw),scope=norm(ctx?.scope||"default"),current=classify(raw,ctx,[]);
  if(!q||current.status!=="clarify"||current.alternatives?.length!==4||!Object.hasOwn(goals,intent)||["help","local"].includes(intent)||typeof verify!=="function"||await verify({query:q,scope,intent,evidence})!==true)return {status:"refused",rules:existing};
  const previous=existing.filter(r=>r.query===q&&r.scope===scope);
  if(previous.some(r=>r.intent!==intent))return {status:"reopen",rules:existing.filter(r=>r.query!==q||r.scope!==scope),conflict:{query:q,scope,intent}};
  if(previous.length)return {status:"unchanged",rules:existing};
  return {status:"admitted",rules:[...existing,{query:q,scope,intent,evidence:clone(evidence)}]};
 }
 return {contracts:clone(contracts),classify,plan,dispatch,learn};
}
async function test(router,lexicon){
 const assert=(v,m)=>{if(!v)throw Error(m)},checks=[];
 const check=(m,v)=>{assert(v,m);checks.push(m)};
 const manifest=router.contracts.map(c=>({id:c.id,provides:c.provides,effect:"read-only",available:true}));
 const route=(q,c={},m=manifest,l=[])=>router.plan(q,c,m,l);
 const ids=p=>p.steps?.map(s=>s.id).join(",");
 check("simple location",ids(route("Find my books"))==="atlas");
 check("actual lexicon inventory",ids(route("Count my books",{selectedFiles:true}))==="living-lexicon");
 check("missing folder",route("Count my books").status==="clarify");
 check("reference required",route("Compare these folders",{selectedFiles:true}).status==="clarify");
 check("diagnosis composition",ids(route("Why is my book not showing up in the library?"))==="atlas,motif,loadout,jarvis");
 check("structural composition",ids(route("Are these two mathematical structures equivalent?"))==="motif-structural,dogram,fir-structural");
 check("evidence composition",ids(route("Compare these sources of evidence"))==="atlas,motif-evidence,fir-evidence");
 check("method selection",ids(route("Which method should I choose?"))==="memento-methods");
 check("effect request is review only",route("Delete duplicate books").status==="review");
 check("negation preserved",route("Find my books without old ones").status==="clarify");
 check("ambiguous compound",route("Find sources and compare evidence").status==="clarify");
 check("unavailable alternative",ids(route("Find my books",{},manifest.filter(m=>m.id!=="atlas")))==="memento-search");
 check("missing capability reported",route("Are these equivalent?",{},manifest.filter(m=>m.id!=="dogram")).missing.includes("structural-test"));
 check("wrong manifest type excluded",ids(route("Find my books",{},manifest.map(m=>m.id==="atlas"?{...m,provides:"other"}:m)))==="memento-search");
 check("write adapter excluded",ids(route("Find my books",{},manifest.map(m=>m.id==="atlas"?{...m,effect:"write"}:m)))==="memento-search");
 check("duplicate registration excluded",ids(route("Find my books",{},[...manifest,manifest[0]]))==="memento-search");
 let calls=0;const adapters=Object.fromEntries(router.contracts.map(c=>[c.id,async x=>{calls++;return {type:c.provides,evidence:"fixture:"+c.id,inputTypes:Object.keys(x.inputs)}}]));
 const verify=async({step,value})=>value.evidence==="fixture:"+step.id;
 check("preview does not call adapter",(await router.dispatch("Find my books",{},manifest,adapters,verify)).status==="preview"&&calls===0);
 const done=await router.dispatch("Why is my book not showing up?",{},manifest,adapters,verify,{run:true});
 check("typed local mock dispatch",done.status==="completed"&&done.outputs[0].type==="diagnosis-plan"&&done.outputs[0].inputTypes.includes("effect-assessment")&&calls===4);
 const fallback=await router.dispatch("Find my books",{},manifest,{...adapters,atlas:async()=>{throw Error("offline")}},verify,{run:true});
 check("runtime failure reroutes",fallback.status==="completed"&&fallback.attempts.length===2&&fallback.outputs[0].evidence==="fixture:memento-search");
 const forged=await router.dispatch("Find my books",{},manifest,{atlas:async()=>({type:"source-index",evidence:"unverified"})},verify,{run:true});
 check("unverified output not admitted",forged.status!=="completed");
 const declined=await router.dispatch("Publish my book",{},manifest,adapters,verify,{run:true});
 check("effect not dispatched",declined.status==="review");
 const hostVerify=async x=>x.evidence?.review==="fixture-human-confirmed"&&x.intent==="locate";
 const l=await router.learn("where did the paper trail land",{scope:"library"},"locate",{review:"fixture-human-confirmed"},hostVerify);
 // wording deliberately unrecognized by built-in rules
 check("verified exact scoped alias",l.status==="admitted"&&ids(route("where did the paper trail land",{scope:"library"},manifest,l.rules))==="atlas");
 check("does not leak into other scope",route("where did the paper trail land",{scope:"music"},manifest,l.rules).status==="clarify");
 check("learning requires independent verifier",(await router.learn("something else",{},"locate",{},null)).status==="refused");
 check("learning cannot override effect boundary",(await router.learn("Delete all books",{},"locate",{review:"fixture-human-confirmed"},hostVerify)).status==="refused");
 check("conflict reopens rule",(await router.learn("where did the paper trail land",{scope:"library"},"method",{review:"fixture-human-confirmed"},async()=>true,l.rules)).status==="reopen");
 // Exercise actual Workbench execution with a file-like fixture, no external adapter.
 const real=await lexicon.execute(lexicon.infer("Count my books"),[{name:"book.epub",size:10},{name:"photo.jpg",size:20}],[],"books",async()=>{throw Error("unneeded digest")});
 check("native lexicon real count",real.count===1);
 return {checks,count:checks.length,exampleRoutes:["Find my books","Why is my book not showing up?","Are these structures equivalent?","Compare sources of evidence"].map(q=>({q,route:ids(route(q))})),fallback:fallback.attempts.map(a=>({route:a.route,failed:a.failed})),learning:l.status,nativeCount:real.count};
}
const api={makeRouter,test};
if(typeof module!=='undefined'&&module.exports)module.exports=api;
if(typeof window!=='undefined')window.LivingRouter=api;
if(typeof require!=='undefined'&&typeof module!=='undefined'&&require.main===module){const lexicon=require('./living-lexicon.js');test(makeRouter(lexicon),lexicon).then(x=>console.log(JSON.stringify(x,null,2))).catch(e=>{console.error(e);process.exitCode=1});}
})();
