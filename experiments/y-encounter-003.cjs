'use strict';
// Run: node experiments/y-encounter-003.cjs
// Generated candidate questions, adversarial selection and schema transfer.
function experiment(){
 const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
 // Labels are independent fixture annotations. Neither labels nor record IDs are in observed.
 const row=(id,label,count,phrase,batch,left,right,domain="books")=>({id,label,observed:{count,phrase,batch,domain,leftGroup:left,rightGroup:right}});
 const train=[
 row("t1","duplicates",1,"show same","a","shelf-a","shelf-a"),
 row("t2","compare",2,"check same","b","shelf-a","shelf-b"),
 row("t3","duplicates",1,"show same","a","shelf-c","shelf-c"),
 row("t4","compare",2,"check same","b","shelf-c","shelf-d")];
 const challenge=[
 row("c1","compare",1,"show same","a","shelf-e","planned-f"),
 row("c2","duplicates",2,"check same","b","shelf-f","shelf-f"),
 row("c3","duplicates",1,"check same","b","shelf-g","shelf-g"),
 row("c4","compare",2,"show same","a","shelf-h","shelf-i")];
 const transfer=[
 row("m1","duplicates",2,"same recordings","x","album-12","album-12","music"),
 row("m2","compare",1,"same recordings","x","album-12","planned-13","music"),
 row("m3","compare",2,"check audio","y","album-14","album-15","music"),
 row("m4","duplicates",1,"check audio","y","album-15","album-15","music")];
 const all=[...train,...challenge,...transfer];
 const fields=Object.keys(train[0].observed);
 // Field type tags are supplied by the observation schema, never inferred from label.
 const types={count:"integer",phrase:"utterance",batch:"batch-id",domain:"domain",leftGroup:"group-id",rightGroup:"group-id"};
 const candidates=[];
 for(const field of fields){
  candidates.push({id:`value:${field}`,question:`What is ${field}?`,get:r=>r.observed[field]});
  if(types[field]==="utterance"){
   const words=[...new Set(train.flatMap(r=>r.observed[field].split(/\s+/)))].sort();
   for(const word of words)candidates.push({id:`has:${field}:${word}`,question:`Does ${field} contain ${word}?`,get:r=>r.observed[field].split(/\s+/).includes(word)});
  }
 }
 for(let i=0;i<fields.length;i++)for(let j=i+1;j<fields.length;j++){
  const a=fields[i],b=fields[j];
  if(types[a]!==types[b])continue;
  candidates.push({id:`equal:${a}:${b}`,question:`Are ${a} and ${b} equal?`,get:r=>r.observed[a]===r.observed[b]});
 }
 function learn(c,rows){
  const map=new Map();
  for(const r of rows){const k=c.get(r),labels=map.get(k)||new Set();labels.add(r.label);map.set(k,labels);}
  return r=>{const labels=map.get(c.get(r));return labels?.size===1?[...labels][0]:null};
 }
 function score(p,rows){return {correct:rows.filter(r=>p(r)===r.label).length,wrong:rows.filter(r=>p(r)!==null&&p(r)!==r.label).length,abstain:rows.filter(r=>p(r)===null).length,total:rows.length};}
 const trials=candidates.map(c=>{const p=learn(c,train);return {id:c.id,question:c.question,train:score(p,train),challenge:score(p,challenge)}});
 const perfect=trials.filter(t=>t.train.correct===train.length);
 const survivors=perfect.filter(t=>t.challenge.correct===challenge.length);
 assert(survivors.length===1,"no unique surviving probe");
 const winner=candidates.find(c=>c.id===survivors[0].id);
 assert(winner.id==="equal:leftGroup:rightGroup","unexpected probe");
 const predictor=learn(winner,[...train,...challenge]);
 const transferScore=score(predictor,transfer);
 assert(transferScore.correct===4,"transfer failed");
 const collision={...train[0],id:"collision",label:"compare"};
 const conflicted=learn(winner,[...train,...challenge,collision]);
 assert(conflicted(train[0])===null,"unresolved contradiction must abstain");
 assert(conflicted(train[1])==="compare","other branch should survive");
 const unknown={...train[0],observed:{...train[0].observed,leftGroup:null,rightGroup:null}};
 const guarded=r=>r.observed.leftGroup==null||r.observed.rightGroup==null?null:predictor(r);
 assert(guarded(unknown)===null,"missing operands must not be equal by default");
 return {fixture:all,generated:trials.length,perfectOnTraining:perfect.map(t=>t.id),survivors,transfer:transferScore,missingOperands:"abstain",indistinguishableConflict:"abstain",unaffectedBranch:"compare",trials,executionAuthorized:false,limits:"Synthetic labels, typed observation schema and equality/token/value operators supplied by experimenter. Transfer shares that schema; not a native music engine test."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(),null,2));
