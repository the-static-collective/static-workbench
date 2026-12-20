'use strict';
// CARP 021 — ¿VEO? recognize and return a new property without overwriting the gift.
function experiment(prior){
 const assert=(v,m)=>{if(!v)throw Error(m)};
 assert(prior.word==="¿DOY?"&&prior.receivers.length===2,"predecessor receipt");
 const copy=x=>JSON.parse(JSON.stringify(x)),same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const freeze=x=>{if(x&&typeof x==="object"&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x)}return x};
 const gift=prior.gift,original=JSON.stringify(gift),parent=gift.parent,anchors=Array.from({length:6},(_,i)=>i),fresh=gift.operation.fresh,vertices=[...anchors,fresh];
 const key=([a,b])=>`${Math.min(a,b)}-${Math.max(a,b)}`,keys=es=>[...new Set(es.map(key))].sort(),pairs=vs=>vs.flatMap((a,i)=>vs.slice(i+1).map(b=>[a,b]));
 function inspect(body,p=parent){
  const adj=Array.from({length:7},()=>[]);for(const [a,b] of body.edges){adj[a].push(b);adj[b].push(a)}
  const labels=Array(7).fill(-1);let count=0;for(const v of vertices)if(labels[v]<0){const q=[v];labels[v]=count++;for(let j=0;j<q.length;j++)for(const u of adj[q[j]])if(labels[u]<0){labels[u]=labels[v];q.push(u)}}
  const seedOK=count===2&&same(body.beacons,p.beacons)&&anchors.every(a=>anchors.every(b=>(labels[a]===labels[b])===gift.seed.groups.some(g=>g.vertices.includes(a)&&g.vertices.includes(b))));
  const parentOK=same(keys([...body.edges.filter(e=>!e.includes(fresh)),...pairs(adj[fresh])]),keys(p.edges));
  return {seedOK,parentOK,degree:Math.max(...adj.map(a=>a.length))};
 }
 function see(body,p=parent){
  const trials=body.edges.map((edge,i)=>{const reduced={...body,edges:body.edges.filter((_,j)=>j!==i)};return {lost:key(edge),...inspect(reduced,p)}});
  return {tested:trials.length,seedSurvivors:trials.filter(r=>r.seedOK).length,ancestrySurvivors:trials.filter(r=>r.seedOK&&r.parentOK).length,trials};
 }
 function enumerate(p,cap){
  const out=[];
  for(let mask=0;mask<64;mask++){
   const ns=anchors.filter((_,i)=>mask>>i&1);
   for(const removed of [null,...p.edges]){
    const body={vertices:7,edges:[...p.edges.filter(e=>e!==removed),...ns.map(v=>[v,fresh])],beacons:[...p.beacons]};
    const r=inspect(body,p);if(r.seedOK&&r.parentOK&&r.degree<=cap)out.push({body,seen:see(body,p)});
   }
  }return out;
 }
 const giftView=see(gift.body),views=[3,2].map((cap,i)=>{
  const rows=enumerate(parent,cap),histogram={};for(const r of rows){const k=r.seen.ancestrySurvivors;histogram[k]=(histogram[k]||0)+1}
  assert(rows.length===prior.receivers[i].census.admitted,"recipient census mismatch");
  return {scope:prior.receivers[i].scope,cap,bodies:rows.length,histogram,edgeLossCases:rows.reduce((s,r)=>s+r.seen.tested,0),resilientBodies:rows.filter(r=>r.seen.ancestrySurvivors>0).length};
 });
 assert(giftView.seedSurvivors===3&&giftView.ancestrySurvivors===3&&views[0].resilientBodies===4&&views[1].resilientBodies===0,"unexpected resilience");
 // Hostile control: a cycle already present in the parent can preserve the seed while
 // deleting its edge destroys exact parent recoverability. Search rather than assume.
 const possible=gift.seed.groups.flatMap(g=>pairs(g.vertices)),parents=[];
 for(let m=0;m<2**possible.length;m++){
  const edges=possible.filter((_,i)=>m>>i&1);
  const b={vertices:7,edges:[...edges,[0,fresh]],beacons:parent.beacons};
  const p={vertices:6,edges,beacons:parent.beacons};
  if(inspect(b,p).seedOK)parents.push(p);
 }
 let nearMiss=null,allBodies=0;
 for(const p of parents)for(const row of enumerate(p,6)){allBodies++;const bad=row.seen.trials.find(t=>t.seedOK&&!t.parentOK);if(bad&&!nearMiss)nearMiss={parent:p,body:row.body,loss:bad}}
 assert(parents.length===16&&allBodies===272&&nearMiss,"near miss missing");
 // Verify translation invariance of the observation on the actual named incoming body.
 const names=prior.receivers[0].incoming.body.vertices;
 const mapped=prior.receivers[0].incoming.body;
 const back={vertices:mapped.vertices.length,edges:mapped.edges.map(e=>e.map(v=>names.indexOf(v))),beacons:mapped.beacons.map(v=>names.indexOf(v))};
 assert(same(see(back),giftView),"renaming changed observation");
 const returned=freeze({id:"gift/creo/new-cycle/v1/recognition/edge-loss/v1",relation:"OBSERVATION_OF",source:gift.id,receiver:views[0].scope,claim:"Three individual edge losses preserve both the marked seed and exact parent under the declared reduction.",warrant:{method:"exhaustive single-edge deletion",tested:giftView.tested,surviving:giftView.ancestrySurvivors},witnesses:giftView.trials.filter(t=>t.seedOK&&t.parentOK).map(t=>t.lost),limits:"At most one edge lost; not all losses survivable."});
 const sourceCopy=freeze({gift,receivedObservations:[returned]});
 assert(JSON.stringify(sourceCopy.gift)===original&&!Object.hasOwn(gift,"receivedObservations"),"origin overwritten");
 assert(!JSON.stringify(gift).includes("edge-loss"),"not a new observation relative to source receipt");
 return {word:"¿VEO?",giftView,views,nearMiss,expandedAudit:{parents:parents.length,bodies:allBodies},returned,controls:{sourceUnchanged:true,translationInvariant:true,distinctLocalScopes:true,nearMissRefused:true},executionAuthorized:false,limits:"Recipient-side observation chosen by author; computed by exhaustive single-edge deletion. Source and recipient are synthetic worlds in one process, not independent human or empirical observers. Return receipt is local data, not a network transfer or cryptographic proof. No production integration."};
}
module.exports={experiment};
if(require.main===module){const a=require('./y-encounter-015-016.cjs').experiment();const b=require('./y-encounter-017.cjs').experiment(a);const c=require('./y-encounter-018.cjs').experiment(b);const d=require('./y-encounter-019.cjs').experiment(c);const e=require('./y-encounter-020.cjs').experiment(d);console.log(JSON.stringify(experiment(e),null,2));}
