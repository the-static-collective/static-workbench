'use strict';
// Run: node experiments/y-encounter-004.cjs
// Reuses the 003 fixture; no field names or positions reach the blind decoder.
function experiment(fixture){
 const assert=(v,m)=>{if(!v)throw Error(m);};
 const train=fixture.filter(r=>r.id.startsWith("t"));
 const challenge=fixture.filter(r=>r.id.startsWith("c"));
 const transfer=fixture.filter(r=>r.id.startsWith("m"));
 assert(train.length===4&&challenge.length===4&&transfer.length===4,"fixture counts");
 const permutations=a=>a.length===0?[[]]:a.flatMap((x,i)=>permutations(a.filter((_,j)=>j!==i)).map(p=>[x,...p]));
 const perms=permutations([0,1,2,3,4,5]);
 const slots=r=>Object.entries(r.observed).map(([name,value])=>({value,mark:name==="leftGroup"||name==="rightGroup"}));
 const permute=(a,p)=>p.map(i=>a[i]);
 // No field names, positions, or role marks reach the first signature.
 function partition(values){
  const counts=new Map();
  for(const value of values)counts.set(value,(counts.get(value)||0)+1);
  return [...counts.values()].sort((a,b)=>b-a).join(",");
 }
 const blind=a=>partition(a.map(x=>x.value));
 // The second decoder receives only a local one-bit operand mark, not a name.
 function marked(a){
  const operands=a.filter(x=>x.mark).map(x=>x.value);
  return operands.length===2&&operands.every(v=>v!==null&&v!==undefined)?partition(operands):null;
 }
 function learn(examples,probe){
  const map=new Map();
  for(const [a,label] of examples){
   const k=probe(a);if(k===null)continue;
   const s=map.get(k)||new Set();s.add(label);map.set(k,s);
  }
  return a=>{const k=probe(a),s=map.get(k);return k!==null&&s?.size===1?[...s][0]:null;};
 }
 const examples=train.map(r=>[slots(r),r.label]);
 const blindPredict=learn(examples,blind);
 const markPredict=learn(examples,marked);
 function score(rows,predict){
  let correct=0,wrong=0,abstain=0;
  for(const r of rows)for(const p of perms){
   const result=predict(permute(slots(r),p));
   if(result===null)abstain++;else if(result===r.label)correct++;else wrong++;
  }
  return {correct,wrong,abstain,total:rows.length*perms.length};
 }
 const scores={blind:{train:score(train,blindPredict),challenge:score(challenge,blindPredict),transfer:score(transfer,blindPredict)},marked:{train:score(train,markPredict),challenge:score(challenge,markPredict),transfer:score(transfer,markPredict)}};
 for(const suite of Object.values(scores))for(const s of Object.values(suite))assert(s.correct===s.total,"permutation test failed");
 // Two records with exactly the same anonymous multiset but different operand membership.
 const a=[{value:1,mark:false},{value:"show same",mark:false},{value:"shelf-a",mark:false},{value:"books",mark:false},{value:"a",mark:true},{value:"a",mark:true}];
 const b=[{value:1,mark:false},{value:"show same",mark:false},{value:"a",mark:false},{value:"books",mark:false},{value:"a",mark:true},{value:"shelf-a",mark:true}];
 const bag=x=>x.map(o=>JSON.stringify(o.value)).sort().join("|");
 assert(bag(a)===bag(b)&&blind(a)===blind(b),"not identical anonymous bags");
 assert(marked(a)!==marked(b),"mark did not separate");
 const collision=[{observed:null,label:"duplicates",a},{observed:null,label:"compare",a:b}];
 const reopened=learn([...examples,...collision.map(x=>[x.a,x.label])],blind);
 assert(reopened(a)===null&&reopened(b)===null,"collision must reopen fork");
 assert(blindPredict(a)==="duplicates"&&blindPredict(b)==="duplicates","expected blind false positive");
 let repair=0;
 for(const p of perms){assert(markPredict(permute(a,p))==="duplicates"&&markPredict(permute(b,p))==="compare","marked repair failed");repair+=2;}
 assert(markPredict(a.map(x=>({...x,mark:false})))===null,"missing role must abstain");
 assert(markPredict(a.map(x=>x.mark?{...x,value:null}:x))===null,"missing operand must abstain");
 return {permutationsPerEncounter:perms.length,encounters:fixture.length,scores,collision:{sameAnonymousMultiset:true,signature:blind(a),oldPrediction:[blindPredict(a),blindPredict(b)],afterCounterexample:[reopened(a),reopened(b)],markedPredictions:[markPredict(a),markPredict(b)],markedPermutationChecks:repair,missingMark:"abstain",missingOperand:"abstain"},executionAuthorized:false,limits:"Synthetic 003 fixture. The equality-count signature and one-bit role annotation are experimenter supplied. Permutations are exhaustive transformations, not independent human encounters. The role annotation must be supplied by an owning instrument, not guessed."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(require('./y-encounter-003.cjs').experiment().fixture),null,2));
