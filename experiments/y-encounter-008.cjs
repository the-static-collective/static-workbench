'use strict';
function experiment(){
const assert=(v,m)=>{if(!v)throw Error(m)};
const train=[[1,1],[1,2],[2,1],[2,2]],test=[[3,3],[3,4],[4,3],[4,4]];
const ops={A:{in:"pair",out:"number",f:x=>x[0]},B:{in:"pair",out:"number",f:x=>x[1]},D:{in:"pair",out:"number",f:x=>x[0]-x[1]},Z:{in:"number",out:"bit",f:x=>Number(x===0)},N:{in:"bit",out:"bit",f:x=>1-x}};
const target=x=>Number(x[0]===x[1]);
function run(word,x){return word.reduce((v,k)=>ops[k].f(v),x)}
let frontier=[{word:[],type:"pair"}],tested=[],winner=null;
for(let depth=1;depth<=4&&!winner;depth++){frontier=frontier.flatMap(p=>Object.entries(ops).filter(([k,o])=>o.in===p.type).map(([k,o])=>({word:[...p.word,k],type:o.out})));for(const p of frontier.filter(p=>p.type==="bit")){const fits=train.every(x=>run(p.word,x)===target(x));tested.push({word:p.word.join(""),fits});if(fits&&!winner)winner=p.word;}}
assert(winner?.join("")==="DZ","unexpected word");
assert(test.every(x=>run(winner,x)===target(x)),"verification failed");
const exhaustive=Array.from({length:29},(_,a)=>Array.from({length:29},(_,b)=>[a,b])).flat();
assert(exhaustive.every(x=>run(winner,x)===target(x)),"finite audit failed");
const decoder=x=>[x,run(winner,x)];assert(exhaustive.every(x=>JSON.stringify(decoder(x)[0])===JSON.stringify(x)),"old observation lost");
const hostile=[{x:[1,1],label:1},{x:[1,1],label:0}];assert(!hostile.every(r=>run(winner,r.x)===r.label),"hostile conflict missed");
return {tested,word:winner.join(""),address:"word/pair-equality/DZ/v1",train:4,heldOut:4,finiteAudit:841,oldObservationPreserved:true,hostile:"reopen expanded-world claim; original finite warrant retained",executionAuthorized:false,limits:"Typed primitive library and equality oracle supplied; bounded enumeration, not unrestricted invention. Audit overlaps training and verification."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(),null,2));
