'use strict';
// CARP 017 — paired inquiry, regenerate while retaining the declared seed.
function experiment(prior){
 const assert=(v,m)=>{if(!v)throw Error(m)};
 assert(prior.question.census.solutions===144&&prior.checks.length===12,"unexpected predecessor receipt");
 const n=6,scope="soy/marked-partition/v1",E=Array.from({length:n},(_,a)=>Array.from({length:n-a-1},(_,j)=>[a,a+j+1])).flat();
 const key=body=>JSON.stringify([body.edges.map(e=>[...e].sort((a,b)=>a-b).join("-")).sort(),[...body.beacons].sort((a,b)=>a-b)]);
 function distill(body){
  if(!body||!Array.isArray(body.edges)||!Array.isArray(body.beacons)||body.edges.some(e=>!Array.isArray(e)||e.length!==2||e.some(v=>!Number.isInteger(v)||v<0||v>=n)||e[0]===e[1])||new Set(body.edges.map(e=>[...e].sort().join("-"))).size!==body.edges.length||body.beacons.length!==2||new Set(body.beacons).size!==2||body.beacons.some(v=>!Number.isInteger(v)||v<0||v>=n))return null;
  const adj=Array.from({length:n},()=>[]);for(const [a,b] of body.edges){adj[a].push(b);adj[b].push(a)}
  const labels=Array(n).fill(-1),groups=[];for(let i=0;i<n;i++)if(labels[i]===-1){const q=[i];labels[i]=groups.length;for(let j=0;j<q.length;j++)for(const v of adj[q[j]])if(labels[v]===-1){labels[v]=labels[i];q.push(v)}groups.push(q.sort((a,b)=>a-b))}
  if(groups.length!==2||groups.some(g=>g.length!==3||g.filter(v=>body.beacons.includes(v)).length!==1))return null;
  return {scope,groups:groups.map(vertices=>({vertices,beacon:vertices.find(v=>body.beacons.includes(v))}))};
 }
 const sig=s=>JSON.stringify(s);
 function generate(seed){const candidates=E.filter(([a,b])=>seed.groups.some(g=>g.vertices.includes(a)&&g.vertices.includes(b)));const beacons=seed.groups.map(g=>g.beacon),out=[];
  for(let mask=0;mask<2**candidates.length;mask++){const body={edges:candidates.filter((_,i)=>mask>>i&1),beacons:[...beacons]};const residue=distill(body);if(residue&&sig(residue)===sig(seed))out.push(body)}
  return out;
 }
 function soy(body,seen=new Set(),condition=()=>true){
  const seed=distill(body);if(!seed)return {status:"inward-refused",trace:["¿"],body};
  const family=generate(seed);const admissible=family.filter(x=>key(x)!==key(body)&&!seen.has(key(x))&&condition(x));
  if(!admissible.length)return {status:"no-novel-witness",seed,body,trace:["¿","S","O","Y","?"],family:family.length};
  const next=admissible[0],residue=distill(next);
  assert(sig(residue)===sig(seed)&&key(next)!==key(body),"roundtrip failed");
  return {status:"witnessed",seed,body:next,trace:[{glyph:"¿",seed},{glyph:"S",candidates:family.length},{glyph:"O",invariant:scope},{glyph:"Y",novelCandidates:admissible.length},{glyph:"?",matches:true}]};
 }
 const initial=prior.comma.branches[0].body,seed=distill(initial);assert(seed,"invalid initial body");
 const family=generate(seed),seen=new Set([key(initial)]),steps=[];let current=initial;
 while(true){const r=soy(current,seen);if(r.status!=="witnessed"){assert(r.status==="no-novel-witness","wrong terminal status");break}steps.push(r);seen.add(key(r.body));current=r.body;}
 assert(family.length===16&&seen.size===16&&steps.length===15,"novelty exhaustion");
 const originalKey=key(initial);let ordered=0;for(const a of family)for(const b of family)if(key(a)!==key(b)){const r=soy(a,new Set(),x=>key(x)===key(b));assert(r.status==="witnessed"&&key(r.body)===key(b),"pair transition");ordered++}
 const wrongAncestry={edges:[[0,3],[3,4],[1,2],[2,5]],beacons:[0,1]},wrongBeacon={edges:initial.edges,beacons:[1,3]},bridge={edges:[...initial.edges,[2,3]],beacons:initial.beacons};
 const controls={wrongAncestry:sig(distill(wrongAncestry))!==sig(seed),wrongBeacon:sig(distill(wrongBeacon))!==sig(seed),bridge:soy(bridge).status==="inward-refused",impossible:soy(initial,new Set(),x=>x.edges.length===7).status==="no-novel-witness",unchanged:key(initial)===originalKey};
 assert(Object.values(controls).every(Boolean),"hostile control failed");
 const allSeeds=new Map();for(let a=0;a< n;a++)for(let b=a+1;b<n;b++)for(let c=b+1;c<n;c++){const left=[a,b,c];if(!left.includes(0))continue;const right=Array.from({length:n},(_,i)=>i).filter(i=>!left.includes(i));for(const u of left)for(const v of right){const s={scope,groups:[{vertices:left,beacon:u},{vertices:right,beacon:v}]};allSeeds.set(sig(s),s)}}
 let globalBodies=0;for(const s of allSeeds.values())for(const body of generate(s)){assert(sig(distill(body))===sig(s),"global roundtrip");globalBodies++}
 assert(allSeeds.size===90&&globalBodies===1440,"global census");
 return {word:"¿SOY?",seed,family:family.length,novelGenerations:steps.length,orderedNovelTransitions:ordered,global:{seeds:allSeeds.size,bodies:globalBodies},first:steps[0],last:steps.at(-1),controls,exhaustion:"No new body remains under this fixed finite grammar and seen set.",executionAuthorized:false,limits:"Supplied graph grammar, exact labeled component memberships and beacon identities, and deterministic novelty policy. Not a model of personal identity or consciousness. Recovered seed is a declared decoder result; novelty means changed labeled graph body, not necessarily nonisomorphic structure. Prior 015–016 receipt replayed. No production integration."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(require('./y-encounter-015-016.cjs').experiment()),null,2));
