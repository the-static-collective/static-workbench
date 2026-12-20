'use strict';
// CARP 012 — target-relative invariants of invariants; FIR numeral-removal and near-miss controls.
function experiment(prior){
 const assert=(v,m)=>{if(!v)throw Error(m)};
 assert(prior.audit.orbitCoverage===841&&prior.admission.address==="word/pair-equality/DZ/v1","prior receipt");
 const pairs=n=>Array.from({length:n},(_,a)=>Array.from({length:n},(_,b)=>[a,b])).flat();
 const swap=i=>x=>x===i?i+1:x===i+1?i:x;
 function permutationWorld(n){return {points:pairs(n),gens:Array.from({length:n-1},(_,i)=>p=>p.map(swap(i))),target:([a,b])=>Number(a===b),probes:{first:([a])=>a,match:([a,b])=>a===b?"same":"different",constant:()=>0}}}
 const mod=x=>((x%29)+29)%29;
 const affine={points:pairs(29),gens:[([a,b])=>[mod(a+1),mod(b+1)],([a,b])=>[mod(2*a),mod(2*b)]],target:([a,b])=>Number(a===b),probes:{difference:([a,b])=>mod(a-b),DZ:([a,b])=>Number(a===b),constant:()=>0}};
 const cube={points:Array.from({length:8},(_,i)=>[i>>2,(i>>1)&1,i&1]),gens:[([a,b,c])=>[a^1,b^1,c],([a,b,c])=>[a,b,c^1]],target:([a,b])=>a^b,probes:{first:([a])=>a,parity:([a,b])=>a^b,constant:()=>0}};
 const worlds=[["affine",affine],["renaming-3",permutationWorld(3)],["renaming-5",permutationWorld(5)],["paired-bit-flips",cube]];
 function factor(a,b,points){const m=new Map();for(const x of points){const k=b(x),v=a(x);if(m.has(k)&&m.get(k)!==v)return false;m.set(k,v)}return true}
 function partition(f,points){const m=new Map();for(const x of points){const k=f(x);m.set(k,(m.get(k)||0)+1)}return [...m.values()].sort((a,b)=>a-b)}
 function recover(w){
  const invariant=f=>w.points.every(x=>w.gens.every(g=>Object.is(f(x),f(g(x)))));
  const trials=Object.entries(w.probes).map(([name,f])=>({name,invariant:invariant(f),sufficient:factor(w.target,f,w.points)}));
  const candidates=trials.filter(t=>t.invariant&&t.sufficient);
  assert(candidates.length===1,"ambiguous or missing local residue");
  const name=candidates[0].name,f=w.probes[name];
  return {name,f,receipt:{name,points:w.points.length,partition:partition(f,w.points),mutualFactorization:factor(w.target,f,w.points)&&factor(f,w.target,w.points),trials}};
 }
 const recovered=worlds.map(([name,w])=>({world:name,w,...recover(w)}));
 // The relation between local invariants is a target-relative property, not shared cardinality.
 const signature=(f,w)=>({invariant:w.points.every(x=>w.gens.every(g=>Object.is(f(x),f(g(x))))),sufficient:factor(w.target,f,w.points),minimal:factor(f,w.target,w.points),nonconstant:new Set(w.points.map(f)).size>1});
 const qualifies=s=>s.invariant&&s.sufficient&&s.minimal&&s.nonconstant;
 const audits=recovered.map(r=>({world:r.world,...r.receipt,signature:signature(r.f,r.w)}));
 assert(audits.every(a=>qualifies(a.signature)),"local admission failure");
 // Rename every output to a fresh opaque identity, independently in each world.
 for(const r of recovered){const codes=new Map();const renamed=x=>{const k=r.f(x);if(!codes.has(k))codes.set(k,Object.freeze({id:codes.size}));return codes.get(k)};assert(JSON.stringify(signature(renamed,r.w))===JSON.stringify(signature(r.f,r.w)),"renaming changed structural signature")}
 // Same two classes and sizes, wrong target; same target but excess preserved detail.
 const hostileWorld={points:cube.points,gens:[x=>x],target:cube.target};
 const wrong=([a,b,c])=>c,overspecified=([a,b,c])=>`${a^b}:${c}`,constant=()=>0;
 const controls=[["same-binary-cardinality",wrong],["sufficient-but-not-minimal",overspecified],["constant",constant]].map(([name,f])=>({name,partition:partition(f,hostileWorld.points),signature:signature(f,hostileWorld)}));
 assert(controls.every(c=>!qualifies(c.signature)),"false higher-order gold");
 assert(JSON.stringify(controls[0].partition)===JSON.stringify(audits[3].partition),"bad near-miss");
 return {audits,controls,numeralRemoval:"Each output independently renamed to opaque identities; signature unchanged.",higherOrder:{address:"relation/minimal-invariant-decoder/v1",participants:audits.map(a=>({world:a.world,probe:a.name})),type:"target-relative minimal invariant sufficient decoder",admission:"F within these declared finite worlds",warrant:"generator invariance and mutual factorization; local targets and action fixed"},executionAuthorized:false,limits:"Four authored finite worlds, including replay of 011 mathematical world; other local probes and targets supplied. Higher-order signature explicitly proposed, not synthesized. Same abstract property does not establish common physical mechanism. No native FIR or Dogram runtime invoked."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(require('./y-encounter-011.cjs').experiment(require('./y-encounter-008.cjs').experiment())),null,2));
