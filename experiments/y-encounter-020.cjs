'use strict';
// CARP 020 — ¿DOY? gift, translation, local warrant, and adaptation.
function experiment(prior){
 const assert=(v,m)=>{if(!v)throw Error(m)};
 assert(prior.word==="¿CREO?"&&prior.census.admitted===272,"predecessor receipt");
 const clone=x=>JSON.parse(JSON.stringify(x));
 const freeze=x=>{if(x&&typeof x==="object"&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x)}return x};
 const claim=prior.results.find(r=>r.id==="exists-new-cycle");
 assert(claim.status==="established"&&claim.witness.delta===1,"unexpected source witness");
 const gift=freeze({id:"gift/creo/new-cycle/v1",origin:"y-encounter-019",seed:clone(prior.seed),parent:clone(claim.witness.parent),body:clone(claim.witness.body),claim:{id:claim.id,scope:"source admitted edit family",status:claim.status},operation:{fresh:6,allowDeleteAtMost:1,reduce:"eliminate fresh vertex and complete neighbor clique"}});
 const original=JSON.stringify(gift);
 const names=["amber","reed","stone","river","moss","fern","lantern"];
 const pairs=vs=>vs.flatMap((a,i)=>vs.slice(i+1).map(b=>[a,b]));
 const ek=([a,b])=>JSON.stringify([a,b].sort()),keys=es=>[...new Set(es.map(ek))].sort(),eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 function receive(gift,names,cap){
  if(names.length!==7||names.some(x=>typeof x!=="string"||!x)||new Set(names).size!==7)return {status:"refused",reason:"nonbijective address mapping"};
  const scope=`receiver/degree-cap-${cap}/v1`,trace=[{op:"receive",id:gift.id,origin:gift.origin},{op:"I",claim:gift.claim.id,reason:"origin warrant is not recipient admission"}];
  const mapBody=b=>({vertices:names.slice(0,b.vertices),edges:b.edges.map(e=>e.map(i=>names[i])),beacons:b.beacons.map(i=>names[i])});
  const parent=mapBody(gift.parent),incoming=mapBody(gift.body),fresh=names[gift.operation.fresh],groups=gift.seed.groups.map(g=>({vertices:g.vertices.map(i=>names[i]),beacon:names[g.beacon]}));
  function inspect(body){
   const adj=new Map(body.vertices.map(v=>[v,[]]));
   for(const [a,b] of body.edges){adj.get(a).push(b);adj.get(b).push(a)}
   const comp=new Map();let i=0;for(const v of body.vertices)if(!comp.has(v)){const q=[v];comp.set(v,i);for(let j=0;j<q.length;j++)for(const w of adj.get(q[j]))if(!comp.has(w)){comp.set(w,i);q.push(w)}i++}
   const seedOK=i===2&&eq(body.beacons,parent.beacons)&&parent.vertices.every(a=>parent.vertices.every(b=>(comp.get(a)===comp.get(b))===groups.some(g=>g.vertices.includes(a)&&g.vertices.includes(b))));
   const reduced=keys([...body.edges.filter(e=>!e.includes(fresh)),...pairs(adj.get(fresh))]);
   const parentOK=eq(reduced,keys(parent.edges));
   const degree=Math.max(...[...adj.values()].map(a=>a.length));
   const delta=body.edges.length-body.vertices.length-(parent.edges.length-parent.vertices.length);
   return {seedOK,parentOK,degree,delta,admitted:seedOK&&parentOK&&degree<=cap};
  }
  const imported=inspect(incoming);
  trace.push({op:imported.admitted?"P":"refuse",claim:"incoming-body-admissible",warrant:imported});
  const all=[];
  for(let m=0;m<2**parent.vertices.length;m++){
   const ns=parent.vertices.filter((_,i)=>m>>i&1);
   for(const removed of [null,...parent.edges]){
    const body={vertices:[...parent.vertices,fresh],edges:[...parent.edges.filter(e=>e!==removed),...ns.map(v=>[v,fresh])],beacons:[...parent.beacons]};
    all.push({body,receipt:inspect(body)});
   }
  }
  const admitted=all.filter(x=>x.receipt.admitted),cycles=admitted.filter(x=>x.receipt.delta>0);
  const judgment=cycles.length?"exists-new-cycle":"not:exists-new-cycle";
  trace.push({op:"P",claim:judgment,warrant:{scope,enumerated:all.length,admitted:admitted.length,cycleWitnesses:cycles.length}});
  const incomingKey=JSON.stringify(keys(incoming.edges)),adaptation=admitted.find(x=>JSON.stringify(keys(x.body.edges))!==incomingKey)??null;
  if(adaptation)trace.push({op:"R",type:"DERIVED_FROM",source:gift.id,target:`${scope}/adaptation`});
  return {status:"received",scope,sourceClaimInherited:false,incoming:{body:incoming,receipt:imported},census:{enumerated:all.length,admitted:admitted.length,cycleWitnesses:cycles.length},judgment,adaptation,trace};
 }
 const open=receive(gift,names,3),narrow=receive(gift,names,2),collision=receive(gift,[...names.slice(0,6),names[0]],3);
 const controls={sourceUnchanged:JSON.stringify(gift)===original&&Object.isFrozen(gift.body.edges[0]),bijectiveTransfer:open.incoming.receipt.admitted,localRefusal:!narrow.incoming.receipt.admitted&&narrow.incoming.receipt.seedOK&&narrow.incoming.receipt.parentOK,localCounterclaim:open.judgment==="exists-new-cycle"&&narrow.judgment==="not:exists-new-cycle",adaptation:narrow.adaptation?.receipt.admitted===true&&narrow.adaptation.receipt.delta===0,collision:collision.status==="refused",noInheritedAuthority:!open.sourceClaimInherited&&!narrow.sourceClaimInherited,localWarrants:open.trace[1].op==="I"&&narrow.trace[1].op==="I"};
 assert(Object.values(controls).every(Boolean),"transfer controls failed");
 return {word:"¿DOY?",gift,receivers:[open,narrow],collision,controls,executionAuthorized:false,limits:"Source witness and finite one-fresh-vertex edit grammar replayed from 019. Recipient names and degree caps supplied. Recipient claims apply only to this translated parent and enumerated edit family; no authority or execution permission transfers. Local immutable provenance is not cryptographic authentication. Not deployed or integrated into production."};
}
module.exports={experiment};
if(require.main===module){const a=require('./y-encounter-015-016.cjs').experiment();const b=require('./y-encounter-017.cjs').experiment(a);const c=require('./y-encounter-018.cjs').experiment(b);const d=require('./y-encounter-019.cjs').experiment(c);console.log(JSON.stringify(experiment(d),null,2));}
