'use strict';
// CARP 023 — ¿AMAMOS? reciprocal cultivation without compulsory adoption.
function experiment(doy,somos){
 const assert=(v,m)=>{if(!v)throw Error(m)},eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const freeze=x=>{if(x&&typeof x==="object"&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x)}return x};
 assert(doy.word==="¿DOY?"&&somos.word==="¿SOMOS?"&&somos.receipt.warrant.positive===8,"predecessor receipts");
 const gift=doy.gift,p=gift.parent,scope=somos.receipt.scope,source=somos.receipt.id,fresh=gift.operation.fresh,anchors=Array.from({length:6},(_,i)=>i);
 const pairs=vs=>vs.flatMap((a,i)=>vs.slice(i+1).map(b=>[a,b]));
 const ek=([a,b])=>`${Math.min(a,b)}-${Math.max(a,b)}`,keys=es=>[...new Set(es.map(ek))].sort();
 function structural(edges){
  const adj=Array.from({length:7},()=>[]);for(const [a,b] of edges){adj[a].push(b);adj[b].push(a)}
  const labels=Array(7).fill(-1);let k=0;for(let i=0;i<7;i++)if(labels[i]<0){const q=[i];labels[i]=k++;for(let j=0;j<q.length;j++)for(const w of adj[q[j]])if(labels[w]<0){labels[w]=labels[i];q.push(w)}}
  const seedOK=k===2&&anchors.every(a=>anchors.every(b=>(labels[a]===labels[b])===gift.seed.groups.some(g=>g.vertices.includes(a)&&g.vertices.includes(b))));
  const parentOK=eq(keys([...edges.filter(e=>!e.includes(fresh)),...pairs(adj[fresh])]),keys(p.edges));
  return {seedOK,parentOK};
 }
 function viewA(edges){let safeLosses=0;for(let i=0;i<edges.length;i++){const r=structural(edges.filter((_,j)=>i!==j));if(r.seedOK&&r.parentOK)safeLosses++}return {...structural(edges),safeLosses}}
 function viewB(edges){const degree=Array(7).fill(0);for(const [a,b] of edges){degree[a]++;degree[b]++}return {maxDegree:Math.max(...degree)}}
 const rows=[];
 for(let mask=0;mask<64;mask++)for(const removed of [null,...p.edges]){
  const ns=anchors.filter((_,i)=>mask>>i&1),edges=[...p.edges.filter(e=>e!==removed),...ns.map(v=>[v,fresh])];
  rows.push({id:JSON.stringify(keys(edges)),edges,A:viewA(edges),B:viewB(edges)});
 }
 assert(rows.length===somos.worldSize&&new Set(rows.map(r=>r.id)).size===rows.length,"world census");
 const byId=new Map(rows.map(r=>[r.id,r])),valid=r=>r.A.seedOK&&r.A.parentOK;
 const local={A:r=>valid(r)&&r.B.maxDegree<=3,B:r=>valid(r)&&r.B.maxDegree<=2};
 // Each recipient specifies a refinement of its own unchanged admissibility predicate.
 const goal={A:r=>local.A(r)&&r.B.maxDegree===3,B:r=>local.B(r)};
 const lens={A:r=>r.A,B:r=>r.B};
 function certify(test,observe){
  const classes=new Map();for(const r of rows){const k=JSON.stringify(observe(r));const cl=classes.get(k)??{good:true,ids:[]};cl.good=cl.good&&test(r);cl.ids.push(r.id);classes.set(k,cl)}
  return [...classes.values()].filter(c=>c.good).flatMap(c=>c.ids).sort();
 }
 const offer=who=>freeze({scope,source,from:who,to:who==="A"?"B":"A",observations:rows.map(r=>({id:r.id,value:r[who]}))});
 const a=offer("A"),b=offer("B"),snapshot=JSON.stringify([a,b,gift]);
 const initial=who=>freeze({who,scope,cap:who==="A"?3:2,goal:who==="A"?"lawful and degree exactly three":"lawful and degree at most two",certified:certify(goal[who],lens[who]),received:[],executionAuthorized:false});
 const states={A:initial("A"),B:initial("B")};
 function cultivate(state,packet,consent){
  const other=state.who==="A"?"B":"A";
  const refuse=reason=>({status:"refused",reason,state});
  if(consent!==true)return refuse("recipient declined");
  if(packet.scope!==state.scope||packet.source!==source||packet.from!==other||packet.to!==state.who)return refuse("scope, ancestry or recipient mismatch");
  const map=new Map(packet.observations.map(r=>[r.id,r.value]));
  if(map.size!==rows.length||packet.observations.length!==rows.length||rows.some(r=>!map.has(r.id)))return refuse("address mismatch");
  // Local fixture oracle checks the received observations; this is not remote authentication.
  if(rows.some(r=>!eq(map.get(r.id),r[other])))return refuse("observation failed local replay");
  const certified=certify(goal[state.who],r=>[r[state.who],map.get(r.id)]);
  assert(state.certified.every(id=>certified.includes(id)),"lost former option");
  assert(certified.every(id=>local[state.who](byId.get(id))&&goal[state.who](byId.get(id))),"recipient guard");
  const gained=certified.filter(id=>!state.certified.includes(id));
  const next=freeze({...state,certified,received:[...new Set([...state.received,source+":"+other])],executionAuthorized:false});
  return {status:"accepted",state:next,gained,relation:{type:"CULTIVATES",from:other,to:state.who,source,scope,optionsAdded:gained.length}};
 }
 const A=cultivate(states.A,b,true),B=cultivate(states.B,a,true);
 assert(A.status==="accepted"&&B.status==="accepted"&&A.gained.length>0&&B.gained.length>0,"no mutual gain");
 const forged={...a,observations:a.observations.map((r,i)=>i===0?{...r,value:{...r.value,seedOK:!r.value.seedOK}}:r)};
 const controls={declinePreservesState:cultivate(states.B,a,false).state===states.B,wrongScope:cultivate(states.B,{...a,scope:"other"},true).status==="refused",forgedObservation:cultivate(states.B,forged,true).status==="refused",missingAddress:cultivate(states.B,{...a,observations:a.observations.slice(1)},true).status==="refused",replayIdempotent:eq(cultivate(B.state,a,true).state,B.state)&&cultivate(B.state,a,true).gained.length===0,localRulesPreserved:A.state.cap===states.A.cap&&B.state.cap===states.B.cap&&A.state.goal===states.A.goal&&B.state.goal===states.B.goal,sourceUnchanged:JSON.stringify([a,b,gift])===snapshot,noExecutionAuthority:!A.state.executionAuthorized&&!B.state.executionAuthorized,priorOptionsRetained:states.A.certified.every(id=>A.state.certified.includes(id))&&states.B.certified.every(id=>B.state.certified.includes(id))};
 assert(Object.values(controls).every(Boolean),"hostile control failed");
 return {word:"¿AMAMOS?",scope,source,world:rows.length,participants:[{who:"A",cap:3,goal:states.A.goal,localLawful:rows.filter(local.A).length,before:states.A.certified.length,after:A.state.certified.length,gain:A.gained.length,witness:A.gained[0],relation:A.relation},{who:"B",cap:2,goal:states.B.goal,localLawful:rows.filter(local.B).length,before:states.B.certified.length,after:B.state.certified.length,gain:B.gained.length,witness:B.gained[0],relation:B.relation}],controls,executionAuthorized:false,limits:"Authored goals, consent flag, observation lenses, finite shared world and local replay oracle. Cultivation increases certifiable options, not the underlying feasible set. No actual human consent or independent agents; no cryptographic authentication, production integration, or claim to define love."};
}
module.exports={experiment};
if(require.main===module){const a=require('./y-encounter-015-016.cjs').experiment();const b=require('./y-encounter-017.cjs').experiment(a);const c=require('./y-encounter-018.cjs').experiment(b);const d=require('./y-encounter-019.cjs').experiment(c);const e=require('./y-encounter-020.cjs').experiment(d);const f=require('./y-encounter-021.cjs').experiment(e);const g=require('./y-encounter-022.cjs').experiment(e,f);console.log(JSON.stringify(experiment(e,g),null,2));}
