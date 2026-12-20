'use strict';
// CARP 013 — unfold a seed into nonisomorphic bodies and distill them back.
function experiment(prior){
 const assert=(v,m)=>{if(!v)throw Error(m)};
 assert(prior.higherOrder.address==="relation/minimal-invariant-decoder/v1"&&prior.audits.every(a=>Object.values(a.signature).every(Boolean)),"seed receipt invalid");
 const seed={classes:2,nonconstant:true,relation:prior.higherOrder.address};
 // Grow connected undirected simple graphs within each seed class, no cross-class edges.
 // Orbit-like reachability under edge traversal is the independently computed residue.
 function edges(n){return Array.from({length:n},(_,i)=>Array.from({length:n-i-1},(_,j)=>[i,i+j+1])).flat()}
 function components(n,es){
  const adj=Array.from({length:n},()=>[]);for(const [a,b] of es){adj[a].push(b);adj[b].push(a)}
  const labels=Array(n).fill(-1);let k=0;
  for(let i=0;i<n;i++)if(labels[i]===-1){labels[i]=k;const queue=[i];for(let j=0;j<queue.length;j++)for(const v of adj[queue[j]])if(labels[v]===-1){labels[v]=k;queue.push(v)}k++}
  return {labels,count:k};
 }
 function connectedGraphs(n){const e=edges(n),out=[];for(let mask=0;mask<2**e.length;mask++){const g=e.filter((_,i)=>mask>>i&1);if(components(n,g).count===1)out.push(g)}return out}
 function canon(n,es){
  const permutations=a=>a.length===0?[[]]:a.flatMap((x,i)=>permutations(a.filter((_,j)=>i!==j)).map(p=>[x,...p]));
  const set=new Set(es.map(([a,b])=>`${Math.min(a,b)},${Math.max(a,b)}`));
  let best=null;for(const p of permutations(Array.from({length:n},(_,i)=>i))){const s=edges(n).map(([a,b])=>set.has(`${Math.min(p[a],p[b])},${Math.max(p[a],p[b])}`)?"1":"0").join("");if(best===null||s<best)best=s}
  return best;
 }
 const factor=(a,b)=>{const m=new Map();for(let i=0;i<a.length;i++){if(m.has(b[i])&&m.get(b[i])!==a[i])return false;m.set(b[i],a[i])}return true};
 function distill(n,es,projection){
  const c=components(n,es),stable=es.every(([a,b])=>projection[a]===projection[b]);
  const sufficient=factor(projection,c.labels),minimal=factor(c.labels,projection);
  return {classes:c.count,stable,sufficient,minimal,admitted:stable&&sufficient&&minimal&&c.count===seed.classes};
 }
 const counts=[],forms=new Map();let generated=0;
 for(let a=2;a<=5;a++)for(let b=a;b<=5;b++){
  const ga=connectedGraphs(a),gb=connectedGraphs(b),projection=[...Array(a).fill(0),...Array(b).fill(1)];
  let admitted=0;for(const x of ga)for(const y of gb){const es=[...x,...y.map(([u,v])=>[u+a,v+a])];const receipt=distill(a+b,es,projection);assert(receipt.admitted,"roundtrip");admitted++;generated++;}
  const ca=new Map(),cb=new Map();for(const g of ga)ca.set(canon(a,g),g);for(const g of gb)cb.set(canon(b,g),g);
  for(const [ka,x] of ca)for(const [kb,y] of cb){const key=[`${a}:${ka}`,`${b}:${kb}`].sort().join("|");if(!forms.has(key))forms.set(key,{sizes:[a,b],edges:[...x,...y.map(([u,v])=>[u+a,v+a])]})}
  counts.push({sizes:[a,b],labeledConstructions:admitted,unlabeledForms:a===b?ca.size*(ca.size+1)/2:ca.size*cb.size});
 }
 const projection=[0,0,1,1];
 const controls=[{name:"cross-class bridge",edges:[[0,1],[2,3],[1,2]]},{name:"fragmented class",edges:[[0,1]]},{name:"same component count, wrong partition",edges:[[0,2],[1,3]]}].map(x=>({name:x.name,...distill(4,x.edges,projection)}));
 assert(controls.every(c=>!c.admitted),"false form admitted");
 assert(forms.size===counts.reduce((s,r)=>s+r.unlabeledForms,0),"canonical count mismatch");
 const examples=[...forms.values()].filter(f=>f.sizes.join()==="3,3");
 return {seed,counts,generated,distinctUnlabeledForms:forms.size,examples,controls,admission:"finite exhaustive round-trip on declared family",executionAuthorized:false,limits:"Graph grammar, seed class count, projection and component decoder supplied. Enumerates connected components of size 2–5; not unrestricted generation. Distill and generate are complementary, not bijective inverses. No physical or metaphysical mechanism claimed."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(require('./y-encounter-012.cjs').experiment(require('./y-encounter-011.cjs').experiment(require('./y-encounter-008.cjs').experiment()))),null,2));
