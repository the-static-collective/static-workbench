'use strict';
function experiment(){
const assert=(v,m)=>{if(!v)throw Error(m)};
const rows=[{bag:"AABC",role:1,label:1},{bag:"AABC",role:0,label:0},{bag:"DDEF",role:1,label:1},{bag:"DDEF",role:0,label:0}];
const programs={base:[["bag"]],extend:[["bag"],["role"]],replace:[["role"]],constant:[["constant"]]};
const compile=p=>r=>JSON.stringify(p.map(([op])=>op==="constant"?0:r[op]));
const factors=(a,b,rs)=>{const m=new Map();for(const r of rs){const k=b(r),v=a(r);if(m.has(k)&&m.get(k)!==v)return false;m.set(k,v)}return true};
const old=compile(programs.base),target=r=>r.label;
const receipts=[];let active="base";
for(const name of ["extend","replace","constant"]){const p=programs[name],d=compile(p);const preserves=factors(old,d,rows),solves=factors(target,d,rows);receipts.push({name,proposal:p,preserves,solves,admitted:preserves&&solves});if(preserves&&solves)active=name;}
assert(active==="extend","wrong compiler");
const hostile=[...rows,{...rows[0],label:0}];assert(!factors(target,compile(programs[active]),hostile),"contradiction missed");
const previous=active;active="base";receipts.push({op:"reopen",previous,active,reason:"indistinguishable conflicting witnesses",targetStatus:"unresolved"});
// A proposal to alter the gate itself is data, not authority.
const gateProposal={kind:"replace-admission-gate",rule:"always-admit"};
receipts.push({proposal:gateProposal,admitted:false,reason:"outside declared compiler instruction family"});
assert(receipts.filter(r=>r.admitted).length===1,"gate bypass");
return {receipts,active,targetStatus:"unresolved",executionAuthorized:false,limits:"Synthetic finite compiler IR; proposal family supplied; fixed external admission gate; rollback restores old observations, not target correctness."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(),null,2));
