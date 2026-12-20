'use strict';
// CARP 019 — ¿CREO? distinguish construction, belief, witness, and warrant.
function experiment(prior){
 const assert=(v,m)=>{if(!v)throw Error(m)};
 assert(prior.word==="¿PUEDO?"&&prior.admittedEdits===272,"predecessor receipt");
 const seed=prior.seed,n=6,fresh=6,verts=Array.from({length:n},(_,i)=>i),beacons=seed.groups.map(g=>g.beacon);
 const pairs=vs=>vs.flatMap((a,i)=>vs.slice(i+1).map(b=>[a,b]));
 const edgeKey=([a,b])=>`${Math.min(a,b)}-${Math.max(a,b)}`,keys=es=>[...new Set(es.map(edgeKey))].sort();
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 function components(v,edges){const p=Array.from({length:v},(_,i)=>i);const root=i=>{while(p[i]!==i)i=p[i];return i};for(const [a,b] of edges)p[root(a)]=root(b);return p.map((_,i)=>root(i))}
 function validSeed(body){const c=components(body.vertices,body.edges);return new Set(c).size===2&&same(body.beacons,beacons)&&verts.every(a=>verts.every(b=>(c[a]===c[b])===seed.groups.some(g=>g.vertices.includes(a)&&g.vertices.includes(b))))}
 function recover(body){const ns=body.edges.filter(e=>e.includes(fresh)).map(e=>e.find(v=>v!==fresh));return keys([...body.edges.filter(e=>!e.includes(fresh)),...pairs(ns)])}
 const possible=seed.groups.flatMap(g=>pairs(g.vertices)),parents=[];
 for(let m=0;m<2**possible.length;m++){const p={vertices:n,edges:possible.filter((_,i)=>m>>i&1),beacons};if(validSeed(p))parents.push(p)}
 const claims=[
 {id:"exists-new-cycle",quantifier:"exists",domain:"admitted",predicate:r=>r.delta>0},
 {id:"all-preserve-cycle-rank",quantifier:"all",domain:"admitted",predicate:r=>r.delta===0},
 {id:"exists-reduced-cycle-rank",quantifier:"exists",domain:"admitted",predicate:r=>r.delta<0},
 {id:"all-seed-preserving-edits-recover-parent",quantifier:"all",domain:"seed-valid",predicate:r=>r.parentOK},
 {id:"all-leaf-extensions-preserve-cycle-rank",quantifier:"all",domain:"leaf",predicate:r=>r.delta===0}
 ];
 const rows=[],F=[],I=claims.map(c=>c.id),trace=claims.map(c=>({op:"I",claim:c.id}));let tried=0;
 for(const parent of parents)for(let mask=0;mask<2**n;mask++){
  const ns=verts.filter((_,i)=>mask>>i&1);
  for(const removed of [null,...parent.edges]){
   const body={vertices:n+1,edges:[...parent.edges.filter(e=>e!==removed),...ns.map(v=>[v,fresh])],beacons};tried++;
   if(!validSeed(body))continue;
   const parentOK=same(recover(body),keys(parent.edges));
   const delta=(body.edges.length-body.vertices+2)-(parent.edges.length-parent.vertices+2);
   rows.push({parent,body,neighbors:ns,removed,parentOK,delta});
  }
 }
 const admitted=rows.filter(r=>r.parentOK),leaf=admitted.filter(r=>r.neighbors.length===1&&!r.removed);
 assert(tried===prior.candidateEdits&&admitted.length===prior.admittedEdits&&rows.length===prior.admittedEdits+prior.failures.projection,"census differs");
 const domain={admitted,"seed-valid":rows,leaf};
 const results=claims.map(c=>{
  const all=domain[c.domain],positive=all.filter(c.predicate),negative=all.filter(r=>!c.predicate(r));
  assert(all.length>0,"empty domain");
  const proved=c.quantifier==="exists"?positive.length>0:negative.length===0;
  const witness=c.quantifier==="exists"?positive[0]:negative[0];
  if(witness){const objectId="body:"+JSON.stringify([keys(witness.parent.edges),keys(witness.body.edges)]);if(!F.includes(objectId)){F.push(objectId);trace.push({op:"F",claim:objectId,warrant:"constructed explicit labeled body; existence is not certification of another claim"})}}
  const judgment=proved?c.id:"not:"+c.id;F.push(judgment);I.splice(I.indexOf(c.id),1);trace.push({op:"P",claim:judgment,warrant:c.quantifier==="exists"&&proved?"verified witness":c.quantifier==="all"&&!proved?"counterexample":"finite exhaustive domain"});
  return {id:c.id,quantifier:c.quantifier,domain:c.domain,checked:all.length,satisfying:positive.length,violating:negative.length,status:proved?"established":"refuted",witness:witness?{parent:witness.parent,body:witness.body,delta:witness.delta,parentRecoverable:witness.parentOK}:null};
 });
 const histogram={};for(const r of admitted)histogram[r.delta]=(histogram[r.delta]||0)+1;
 assert(results.map(r=>r.status).join()==="established,refuted,refuted,refuted,established","unexpected verdict");
 assert(results[1].witness.delta>0&&results[3].witness.parentRecoverable===false,"counterexample missing");
 assert(F.every(x=>!I.includes(x)),"role overlap");
 return {word:"¿CREO?",seed,census:{tried,seedValid:rows.length,admitted:admitted.length,cycleRankDelta:histogram},results,ledger:{F,I,trace},executionAuthorized:false,limits:"Authored claims, finite graph grammar, exact seed decoder and parent reduction. Independent union-find verification of predecessor census, not independent empirical evidence. The word is an experimental named function, not yet glyph-by-glyph compilation. No production integration."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(require('./y-encounter-018.cjs').experiment(require('./y-encounter-017.cjs').experiment(require('./y-encounter-015-016.cjs').experiment()))),null,2));
