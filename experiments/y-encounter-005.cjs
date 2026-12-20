'use strict';
// Run: node experiments/y-encounter-005.cjs /path/to/regenesis.html
// Exact pinned National Treasure source, no browser or workflow dispatch.
const fs=require('node:fs'), crypto=require('node:crypto');
const PIN='68098c59a0743e84256b4ccd14d6b618ce61adf9';
function run(native, prior){
 const assert=(v,m)=>{if(!v)throw Error(m)},mod=x=>((x%29)+29)%29;
 const nativeChecks=native.tests();assert(nativeChecks.passed===nativeChecks.total,"native tests failed");
 assert(prior.survivors.length===1&&prior.survivors[0].id==="equal:leftGroup:rightGroup","unexpected terminal probe");
 const rows=[];for(let a=0;a<29;a++)for(let b=0;b<29;b++)rows.push({a,b,label:Number(a===b)});
 const key=r=>`${r.a},${r.b}`,trainKeys=new Set(["0,0","0,1","1,0","1,1"]);
 const training=rows.filter(r=>trainKeys.has(key(r))),holdout=rows.filter(r=>!trainKeys.has(key(r)));
 const transforms={raw:r=>[r.a,r.b],difference:r=>[r.a,mod(r.a-r.b)],relation:r=>[r.a,Number(r.a===r.b)]};
 function observe(r,fn){const [a,b]=fn(r);return {a,b,d:mod(b+r.label)};}
 function trial(name,fn){
  const observations=training.map(r=>observe(r,fn));
  const recovered=native.infer(observations);
  const seen=new Set(observations.map(key)),distinct=[],duplicates=new Map();
  for(const row of holdout){const o=observe(row,fn),k=key(o);if(duplicates.has(k))assert(duplicates.get(k)===o.d,"transformed observations conflict");duplicates.set(k,o.d);if(!seen.has(k)){seen.add(k);distinct.push(o);}}
  const verified=native.verify(recovered,distinct);
  function predict(r){if(verified.status!=="verified-on-held-out")return null;const [a,b]=fn(r);const {u,v,w}=recovered.rule;return mod(u*a+v*b+w);}
  const score=holdout.filter(r=>predict(r)===r.label).length;
  return {name,status:recovered.status,candidates:recovered.candidateCount,rule:recovered.rule,verification:verified.status,nativeHeldOut:verified.tested,nativePassed:verified.passed,rawHeldOut:holdout.length,rawCorrect:score,predict};
 }
 const trials=Object.entries(transforms).map(([n,f])=>trial(n,f));
 assert(trials[0].status==="conflict"&&trials[1].status==="conflict","raw or difference unexpectedly affine");
 const winner=trials[2];assert(winner.status==="unique"&&winner.nativePassed===54&&winner.rawCorrect===837,"relational reconstruction failed");
 let renamed=0;
 for(let k=0;k<29;k++)for(const r of rows){const a=mod(7*r.a+k),b=mod(7*r.b+k);assert(winner.predict({a,b})===r.label,"bijective rename failed");renamed++;}
 const loss={a:0,b:0,actualLabel:0};assert(winner.predict(loss)===1,"expected alias collision");
 const conflict=native.infer([...training.map(r=>observe(r,transforms.relation)),{a:0,b:1,d:1}]);assert(conflict.status==="conflict","incompatible relation must refuse");
 return {nativeChecks:{passed:nativeChecks.passed,total:nativeChecks.total},terminalProbe:prior.survivors[0].id,trials:trials.map(({predict,...rest})=>rest),bijectiveRenamingChecks:renamed,lossyIdentityCounterexample:{expected:0,observed:winner.predict(loss),reason:"Distinct operands collapsed to same encoded identity"},conflictingWitness:conflict.status,executionAuthorized:false,limits:"Synthetic equality labels and GF29 encodings supplied; finite transformations selected from previous probe; no general semantic inference or native execution authority."};
}
const extract=html=>{const m=html.match(/const regenesis=function regenesis\(\)\{[\s\S]*?\n\};/);if(!m)throw Error("missing native kernel");return new Function(m[0]+";return regenesis();")();};
if(require.main===module){const bytes=fs.readFileSync(process.argv[2]);const hash=crypto.createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex');if(hash!==PIN)throw Error('REGENESIS blob mismatch');console.log(JSON.stringify(run(extract(bytes.toString('utf8')),require('./y-encounter-003.cjs').experiment()),null,2));}
module.exports={run,extract};
