'use strict';
// CARP 018 — ¿PUEDO? bounded conservative grammar extension.
function experiment(prior){
 const assert=(v,m)=>{if(!v)throw Error(m)};
 assert(prior.word==="¿SOY?"&&prior.family===16&&prior.novelGenerations===15,"predecessor receipt");
 const seed=prior.seed,n=6,extra=6;
 const ekey=([a,b])=>`${Math.min(a,b)}-${Math.max(a,b)}`,normalize=es=>[...new Set(es.map(ekey))].sort().map(s=>s.split("-").map(Number));
 const key=b=>JSON.stringify([b.vertices,normalize(b.edges),[...b.beacons].sort((a,b)=>a-b)]);
 const pairs=vs=>vs.flatMap((a,i)=>vs.slice(i+1).map(b=>[a,b]));
 const anchors=Array.from({length:n},(_,i)=>i),possible=seed.groups.flatMap(g=>pairs(g.vertices)),beacons=seed.groups.map(g=>g.beacon);
 function decoder(b){
  const adj=Array.from({length:b.vertices},()=>[]);for(const [a,c] of b.edges){adj[a].push(c);adj[c].push(a)}
  const seen=new Set(),groups=[];for(let i=0;i<b.vertices;i++)if(!seen.has(i)){const q=[i];seen.add(i);for(let j=0;j<q.length;j++)for(const v of adj[q[j]])if(!seen.has(v)){seen.add(v);q.push(v)}groups.push(q)}
  if(groups.length!==2||groups.some(g=>g.filter(v=>b.beacons.includes(v)).length!==1)||b.beacons.some(v=>v>=n))return null;
  const marks=groups.map(g=>({vertices:g.filter(v=>v<n).sort((a,b)=>a-b),beacon:g.find(v=>b.beacons.includes(v))})).sort((a,b)=>a.vertices[0]-b.vertices[0]);
  return {scope:seed.scope,groups:marks};
 }
 const matches=b=>JSON.stringify(decoder(b))===JSON.stringify(seed);
 function forget(b){if(b.vertices===n)return b;const neighbors=b.edges.filter(e=>e.includes(extra)).map(e=>e.find(v=>v!==extra));return {vertices:n,edges:normalize([...b.edges.filter(e=>!e.includes(extra)),...pairs(neighbors)]),beacons:[...b.beacons]}}
 const old=[];for(let m=0;m<2**possible.length;m++){const b={vertices:n,edges:possible.filter((_,i)=>m>>i&1),beacons};if(matches(b))old.push(b)}
 assert(old.length===16,"old grammar mismatch");
 const oldKeys=new Set(old.map(key)),forms=new Map(),counts={},failures={seed:0,projection:0};let tried=0,accepted=0;
 for(const parent of old)for(let m=0;m<2**n;m++){
  const ns=anchors.filter((_,i)=>m>>i&1);
  for(const remove of [null,...parent.edges]){
   const body={vertices:n+1,edges:normalize([...parent.edges.filter(e=>e!==remove),...ns.map(v=>[v,extra])]),beacons:[...parent.beacons]};tried++;
   const keepsSeed=matches(body),keepsParent=key(forget(body))===key(parent);
   if(!keepsSeed){failures.seed++;continue}if(!keepsParent){failures.projection++;continue}
   assert(!oldKeys.has(key(body)),"not novel");
   const kind=`${ns.length} neighbors / ${remove?"delete edge":"keep edges"}`;
   const row=counts[kind]??={count:0,witness:{parent,body}};row.count++;accepted++;forms.set(key(body),body);
  }
 }
 assert(accepted>0&&forms.size>0&&failures.seed>0&&failures.projection>0,"missing cases");
 assert(Object.values(counts).reduce((s,r)=>s+r.count,0)===accepted&&accepted+failures.seed+failures.projection===tried,"census");
 for(const body of forms.values())assert(matches(body)&&oldKeys.has(key(forget(body))),"expanded grammar round trip");
 function apply(parent,neighbors,remove=null){
  const body={vertices:n+1,edges:normalize([...parent.edges.filter(e=>remove===null||ekey(e)!==ekey(remove)),...neighbors.map(v=>[v,extra])]),beacons:[...parent.beacons]};
  return matches(body)&&key(forget(body))===key(parent)?{status:"admitted",body}:{status:"refused",body:parent};
 }
 const p=old[0],within=p.edges[0],cross=[seed.groups[0].vertices[0],seed.groups[1].vertices[0]];
 const controls={leaf:apply(p,[within[0]]).status==="admitted",subdivision:apply(p,within,within).status==="admitted",cross:apply(p,cross).status==="refused",isolated:apply(p,[]).status==="refused",wrongEdge:apply(p,[within[0]],p.edges[1]).status==="refused",oldGrammarConservative:old.every(b=>key(forget(b))===key(b)&&matches(b))};
 assert(Object.values(controls).every(Boolean),"hostile controls");
 return {word:"¿PUEDO?",seed,oldForms:old.length,candidateEdits:tried,admittedEdits:accepted,newLabeledForms:forms.size,totalLabeledForms:old.length+forms.size,counts,failures,controls,admission:{role:"F",scope:"one fresh vertex; explicit elimination decoder; finite enumerated edits",rule:"preserve exact marked seed and recover exact parent by eliminating fresh vertex and completing its neighbor clique"},executionAuthorized:false,limits:"Supplied graph edit family, seed decoder, elimination rule and finite bound. Search discovers admissible edits, not unrestricted operations; guard itself supplied. Novelty is labeled and seven-vertex bodies differ in order from old six-vertex bodies; not a count of isomorphism classes. No production integration."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(require('./y-encounter-017.cjs').experiment(require('./y-encounter-015-016.cjs').experiment())),null,2));
