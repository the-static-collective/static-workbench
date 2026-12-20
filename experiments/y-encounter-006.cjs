'use strict';
// FIR decoder refinement and targeted reopening; run with node.
function experiment(){
 const assert=(x,m)=>{if(!x)throw Error(m)};
 const rows=[{id:"a",bag:"AABC",roles:"AA",label:1},{id:"b",bag:"AABC",roles:"AB",label:0},{id:"c",bag:"DDEF",roles:"DD",label:1},{id:"d",bag:"DDEF",roles:"DE",label:0},{id:"e",bag:"GGHI",roles:"GG",label:1},{id:"f",bag:"GGHI",roles:"GH",label:0}];
 const train=rows.slice(0,4),test=rows.slice(4);
 const decoders={bag:r=>r.bag,role:r=>Number(r.roles[0]===r.roles[1]),joint:r=>JSON.stringify([r.bag,Number(r.roles[0]===r.roles[1])]),constant:r=>0};
 const factor=(coarse,fine,world)=>{const m=new Map();for(const r of world){const k=fine(r),v=coarse(r);if(m.has(k)&&m.get(k)!==v)return false;m.set(k,v)}return true};
 const ledger=[],F=new Set(),I=new Set(),R=[];
 function propose(id){I.add(id);ledger.push({op:"G",id})}
 function admit(id,warrant){assert(I.has(id)&&warrant,"invalid admission");I.delete(id);F.add(id);ledger.push({op:"P",id,warrant})}
 function reopen(id,reason){if(!F.delete(id))return;I.add(id);ledger.push({op:"U",id,reason});for(const r of R.filter(r=>r.type==="DERIVES_FROM"&&r.parent===id))reopen(r.child,"dependency:"+id)}
 const trials=[];
 for(const [name,d] of Object.entries(decoders)){propose(name);const refinement=factor(decoders.bag,d,rows),separates=factor(r=>r.label,d,train),heldOut=factor(r=>r.label,d,test);const ok=refinement&&separates&&heldOut;trials.push({name,refinement,separates,heldOut,ok});if(ok)admit(name,{kind:"finite-exhaustive",world:rows.map(r=>r.id)});}
 assert(trials.filter(t=>t.ok).map(t=>t.name).join()==="joint","unexpected admission");
 propose("joint-derived");R.push({type:"DERIVES_FROM",parent:"joint",child:"joint-derived"});admit("joint-derived",{kind:"declared dependency"});propose("unrelated");admit("unrelated",{kind:"fixture assumption"});
 const hostile={...rows[0],id:"g",label:0};const expanded=[...rows,hostile];assert(!Object.values(decoders).some(d=>factor(r=>r.label,d,expanded)),"impossible distinction recovered");
 reopen("joint","identical observations with conflicting labels");assert(I.has("joint-derived")&&F.has("unrelated"),"targeted reopening failed");
 assert([...F].every(x=>!I.has(x)),"F/I overlap");
 return {trials,hostile:"no available decoder separates",F:[...F],I:[...I],R,ledger,executionAuthorized:false,limitations:"Finite synthetic worlds; candidate decoders and roles supplied. Held-out test checks separability, not prediction of unseen raw identities. No native Dogram or REGENESIS integration in this specimen."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(),null,2));
