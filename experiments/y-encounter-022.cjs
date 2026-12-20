'use strict';
// CARP 022 — ¿SOMOS? reciprocal observation and strict joint decoder refinement.
function experiment(doy,veo){
 const assert=(v,m)=>{if(!v)throw Error(m)},eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const freeze=x=>{if(x&&typeof x==="object"&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x)}return x};
 assert(doy.word==="¿DOY?"&&veo.word==="¿VEO?"&&veo.giftView.ancestrySurvivors===3,"predecessor receipts");
 const gift=doy.gift,p=gift.parent,scope="somos/source-parent/one-vertex/v1",fresh=gift.operation.fresh,anchors=Array.from({length:6},(_,i)=>i);
 const pairs=vs=>vs.flatMap((a,i)=>vs.slice(i+1).map(b=>[a,b]));
 const ek=([a,b])=>`${Math.min(a,b)}-${Math.max(a,b)}`,keys=es=>[...new Set(es.map(ek))].sort();
 function structural(edges){
  const adj=Array.from({length:7},()=>[]);for(const [a,b] of edges){adj[a].push(b);adj[b].push(a)}
  const labels=Array(7).fill(-1);let k=0;for(let i=0;i<7;i++)if(labels[i]<0){const q=[i];labels[i]=k++;for(let j=0;j<q.length;j++)for(const w of adj[q[j]])if(labels[w]<0){labels[w]=labels[i];q.push(w)}}
  const seedOK=k===2&&anchors.every(a=>anchors.every(b=>(labels[a]===labels[b])===gift.seed.groups.some(g=>g.vertices.includes(a)&&g.vertices.includes(b))));
  const parentOK=eq(keys([...edges.filter(e=>!e.includes(fresh)),...pairs(adj[fresh])]),keys(p.edges));
  return {seedOK,parentOK};
 }
 function viewA(edges){const s=structural(edges);let safeLosses=0;for(let i=0;i<edges.length;i++){const r=structural(edges.filter((_,j)=>i!==j));if(r.seedOK&&r.parentOK)safeLosses++}return {...s,safeLosses}}
 function viewB(edges){const degree=Array(7).fill(0);for(const [a,b] of edges){degree[a]++;degree[b]++}return {maxDegree:Math.max(...degree)}}
 const rows=[];
 for(let mask=0;mask<64;mask++)for(const removed of [null,...p.edges]){
  const ns=anchors.filter((_,i)=>mask>>i&1),edges=[...p.edges.filter(e=>e!==removed),...ns.map(v=>[v,fresh])];
  rows.push({id:JSON.stringify(keys(edges)),A:viewA(edges),B:viewB(edges)});
 }
 assert(rows.length===320&&new Set(rows.map(r=>r.id)).size===320,"world census");
 const left=freeze({scope,observer:"A",localCap:3,observations:rows.map(r=>({id:r.id,value:r.A}))});
 const right=freeze({scope,observer:"B",localCap:2,observations:rows.map(r=>({id:r.id,value:r.B}))});
 const original=JSON.stringify([left,right]);
 function join(a,b){
  if(a.scope!==b.scope||a.scope!==scope||a.observer!=="A"||b.observer!=="B")return {status:"refused",reason:"scope or role mismatch"};
  const bm=new Map(b.observations.map(r=>[r.id,r.value])),am=new Map(a.observations.map(r=>[r.id,r.value]));
  if(am.size!==a.observations.length||bm.size!==b.observations.length||am.size!==bm.size||[...am.keys()].some(k=>!bm.has(k)))return {status:"refused",reason:"address mismatch"};
  return {status:"joined",rows:[...am].map(([id,A])=>({id,A,B:bm.get(id)}))};
 }
 const joint=join(left,right);assert(joint.status==="joined","join refused");
 const valid=r=>r.A.seedOK&&r.A.parentOK;
 const targets={lawfulA:r=>valid(r)&&r.B.maxDegree<=3,lawfulB:r=>valid(r)&&r.B.maxDegree<=2,resilientA:r=>valid(r)&&r.B.maxDegree<=3&&r.A.safeLosses>0,resilientB:r=>valid(r)&&r.B.maxDegree<=2&&r.A.safeLosses>0};
 const lenses={A:r=>r.A,B:r=>r.B,joint:r=>[r.A,r.B]};
 function factor(target,lens){
  const m=new Map();for(const r of joint.rows){const k=JSON.stringify(lens(r)),v=target(r);if(m.has(k)&&m.get(k).value!==v)return {decidable:false,collision:[m.get(k).id,r.id]};m.set(k,{id:r.id,value:v})}return {decidable:true};
 }
 const audit=Object.entries(targets).map(([name,t])=>({name,count:joint.rows.filter(t).length,...Object.fromEntries(Object.entries(lenses).map(([k,f])=>[k,factor(t,f)]))}));
 assert(audit.map(r=>r.count).join()==="14,8,4,0","recipient census");
 const common=audit.find(r=>r.name==="lawfulB");assert(!common.A.decidable&&!common.B.decidable&&common.joint.decidable,"joint not strictly useful");
 assert(audit.every(r=>r.joint.decidable),"joint failed");
 const distinctScopes=left.localCap!==right.localCap;
 const badScope=join(left,{...right,scope:"other-world"}).status==="refused",missing=join(left,{...right,observations:right.observations.slice(1)}).status==="refused",duplicate=join(left,{...right,observations:[...right.observations,right.observations[0]]}).status==="refused";
 const replay=join(left,{...right,observations:[...right.observations].reverse()});assert(eq(joint,replay),"address-based replay failed");
 assert(badScope&&missing&&duplicate&&distinctScopes&&JSON.stringify([left,right])===original,"custody control");
 const receipt=freeze({id:"relation/somos/joint-observation/v1",scope,participants:[{observer:"A",cap:3,contributes:"seed, parent and edge-loss observation"},{observer:"B",cap:2,contributes:"degree observation"}],relation:"JOINTLY_DECIDES",warrant:{target:"lawfulB",worldSize:rows.length,positive:common.count,individualCollisions:{A:common.A.collision,B:common.B.collision}},localAdmissions:{"A":14,"B":8},executionAuthorized:false});
 return {word:"¿SOMOS?",worldSize:rows.length,audit,receipt,controls:{distinctScopes,originalsUnchanged:true,badScope,missing,duplicate,orderIndependent:true},limits:"Authored complementary observation lenses and target predicates on a finite shared candidate world, not autonomous collaboration. A and B retain different local caps. Shared observations resolve a predicate but do not grant authority. Address checks establish local consistency, not authenticated or truthful remote data. No production integration."};
}
module.exports={experiment};
if(require.main===module){const a=require('./y-encounter-015-016.cjs').experiment();const b=require('./y-encounter-017.cjs').experiment(a);const c=require('./y-encounter-018.cjs').experiment(b);const d=require('./y-encounter-019.cjs').experiment(c);const e=require('./y-encounter-020.cjs').experiment(d);const f=require('./y-encounter-021.cjs').experiment(e);console.log(JSON.stringify(experiment(e,f),null,2));}
