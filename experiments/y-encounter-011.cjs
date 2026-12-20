'use strict';
// CARP 011 — smoke, residue, and false gold. Run with node.
function experiment(prior){
 const assert=(x,m)=>{if(!x)throw Error(m)};
 assert(prior.word==="DZ"&&prior.address==="word/pair-equality/DZ/v1","unexpected prior receipt");
 const q=29,mod=x=>((x%q)+q)%q,key=x=>x.join(",");
 const world=Array.from({length:q},(_,a)=>Array.from({length:q},(_,b)=>[a,b])).flat();
 const target=([a,b])=>Number(a===b);
 const D=([a,b])=>mod(a-b),Z=x=>Number(x===0),DZ=x=>Z(D(x));
 const transforms={translate:([a,b])=>[mod(a+1),mod(b+1)],scale:([a,b])=>[mod(2*a),mod(2*b)]};
 const probes={first:([a])=>a,sum:([a,b])=>mod(a+b),difference:D,DZ,constant:()=>0};
 function orbit(seed,gens){
  const seen=new Map([[key(seed),seed]]),queue=[seed];
  for(let i=0;i<queue.length;i++)for(const g of gens){const x=g(queue[i]),k=key(x);if(!seen.has(k)){seen.set(k,x);queue.push(x)}}
  return queue;
 }
 const seeds=[[0,0],[0,1]];
 const smoke=seeds.flatMap(s=>orbit(s,[transforms.translate]));
 const full=seeds.map(s=>orbit(s,Object.values(transforms)));
 const disjoint=new Set(full.flat().map(key));
 assert(full[0].length===29&&full[1].length===812&&disjoint.size===841,"orbit coverage");
 assert(Object.values(transforms).every(g=>new Set(world.map(x=>key(g(x)))).size===world.length),"nonbijective generator");
 function invariant(f,points,gs){return points.every(x=>gs.every(g=>Object.is(f(x),f(g(x)))))}
 function factors(f,points){
  const m=new Map();
  for(const x of points){const k=f(x),y=target(x);if(m.has(k)&&m.get(k)!==y)return false;m.set(k,y)}return true;
 }
 const trials=Object.entries(probes).map(([name,f])=>{
  const survivesSmoke=invariant(f,smoke,[transforms.translate]);
  const separatesSmoke=factors(f,smoke);
  const survivesChallenge=invariant(f,world,[transforms.scale]);
  const survivesAll=invariant(f,world,Object.values(transforms));
  const sufficient=factors(f,world);
  return {name,survivesSmoke,separatesSmoke,survivesChallenge,survivesAll,sufficient,admitted:survivesAll&&sufficient};
 });
 assert(trials.filter(x=>x.admitted).map(x=>x.name).join()==="DZ","unexpected residue");
 assert(trials.find(x=>x.name==="difference").survivesSmoke&&!trials.find(x=>x.name==="difference").survivesChallenge,"false gold missed");
 assert(trials.find(x=>x.name==="constant").survivesAll&&!trials.find(x=>x.name==="constant").sufficient,"constant false gold missed");
 const residues=full.map(xs=>({value:DZ(xs[0]),size:xs.length}));
 assert(full.every(xs=>xs.every(x=>DZ(x)===DZ(xs[0]))),"orbit purity");
 // Destructive map: same observed pair from distinct target classes.
 const collapse=([a,b])=>[a,a],witness=seeds.map(x=>({before:x,after:collapse(x),label:target(x)}));
 assert(key(witness[0].after)===key(witness[1].after)&&witness[0].label!==witness[1].label,"collision missing");
 const composedChecks=world.length*Object.keys(transforms).length;
 const receipt={schema:"y-encounter/question/v1",world:"GF29 ordered pairs",question:"Which observed feature is invariant under the declared affine action and sufficient to decide equality?",transformations:Object.keys(transforms),probes:trials,orbitSizes:residues,admission:{role:"F",address:"word/pair-equality/DZ/v1",warrant:"finite exhaustive generator invariance and target factorization",continuation:{type:"bit",open:true}},hostile:{constant:"invariant but insufficient",difference:"translation invariant but fails scaling",collapse:{status:"refused",witness,reason:"target does not factor through collapsed observations"}},audit:{points:world.length,generatorEdges:composedChecks,smokePoints:smoke.length,orbitCoverage:disjoint.size},executionAuthorized:false,limits:"Supplied probes, generators and equality target; finite exhaustive check, not autonomous choice of questions or independent empirical evidence. The smoke subset overlaps the audit. Continuation is receipt metadata, not integration with 010."};
 return receipt;
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(require('./y-encounter-008.cjs').experiment()),null,2));
