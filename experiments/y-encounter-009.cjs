'use strict';
// Inspired by The Mutiny of the Movable Type, Autodiscography twelve, track 8.
function experiment(prior){
 const assert=(x,m)=>{if(!x)throw Error(m)};
 assert(prior.word==="DZ"&&prior.finiteAudit===841,"prior receipt mismatch");
 const dictionary=[
 ["L",1,"loneliness"],["L",2,"laughter"],["G",3,"gravity"],["G",4,"grace"],["C",5,"crisis"],["C",6,"clementine"],["H",7,"heavy"],["H",8,"home"],["M",9,"mistake"],["M",10,"morning"],["X",11,"auditor cross"],["X",12,"kiss"]
 ].map(([glyph,sense,name])=>({glyph:glyph.charCodeAt(0),sense,name}));
 const pairs=xs=>xs.flatMap(a=>xs.map(b=>({a,b})));
 const train=pairs(dictionary.slice(0,4)),held=pairs(dictionary.slice(4));
 const oracle=({a,b})=>Number(a.glyph===b.glyph&&a.sense!==b.sense);
 // Word DZ from encounter 008, expanded into its original D and Z definitions.
 const D=x=>x[0]-x[1],Z=x=>Number(x===0),DZ=x=>Z(D(x));
 function search(promote){
 const ops=[{k:"G",in:["recordpair"],out:"pair",f:x=>[x.a.glyph,x.b.glyph]},{k:"S",in:["recordpair"],out:"pair",f:x=>[x.a.sense,x.b.sense]},{k:"D",in:["pair"],out:"number",f:D},{k:"Z",in:["number"],out:"bit",f:Z},{k:"N",in:["bit"],out:"bit",f:x=>1-x},{k:"AND",in:["bit","bit"],out:"bit",f:(a,b)=>a*b}];
 if(promote)ops.push({k:"DZ",in:["pair"],out:"bit",f:DZ});
 const levels=[[{type:"recordpair",word:"input",f:x=>x}]];
 let tested=0;
 for(let cost=1;cost<=10;cost++){
 const here=[];for(const op of ops){
 const add=args=>here.push({type:op.out,word:op.k+"("+args.map(a=>a.word).join(",")+")",f:x=>op.f(...args.map(a=>a.f(x)))});
 if(op.in.length===1){for(const a of levels[cost-1])if(a.type===op.in[0])add([a]);}
 else for(let l=0;l<cost;l++){const r=cost-1-l;for(const a of levels[l])if(a.type==="bit")for(const b of levels[r])if(b.type==="bit")add([a,b]);}
 }
 levels.push(here);
 const matches=[];for(const x of here)if(x.type==="bit"){tested++;if(train.every(r=>x.f(r)===oracle(r)))matches.push(x);}
 if(matches.length){const good=matches.filter(x=>held.every(r=>x.f(r)===oracle(r)));assert(good.length,"no verified word at minimum training cost");return {cost,tested,matches:matches.length,verified:good.length,word:good[0].word,eval:good[0].f};}
 }
 throw Error("no word");
 }
 const before=search(false),after=search(true);
 assert(before.cost===8&&after.cost===6,"unexpected costs");
 const audit=pairs(dictionary);assert(audit.every(x=>after.eval(x)===oracle(x)&&before.eval(x)===after.eval(x)),"audit failed");
 const oldL=dictionary[0],newL=dictionary[1];
 assert(after.eval({a:oldL,b:newL})===1&&after.eval({a:oldL,b:oldL})===0,"mutation missed");
 const alias={...newL,sense:oldL.sense};assert(after.eval({a:oldL,b:alias})===0,"expected identity collapse");
 const entry={address:"word/semantic-mutation/v1",expression:after.word,dependsOn:prior.address,warrant:{train:train.length,heldOut:held.length,finiteAudit:audit.length},sourcePreserved:true};
 const strip=({eval:f,...rest})=>rest;
 return {before:strip(before),after:strip(after),entry,hostile:"If distinct meanings receive the same sense ID, mutiny becomes invisible. No admission beyond identity contract.",executionAuthorized:false,scope:"Lyric-inspired authored records and oracle. Search discovers composition, not meanings. Immutable dictionary records model history; no reinterpretation of actual legal documents. Cost counts operation nodes; input references free. Full audit includes training and held-out."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(require('./y-encounter-008.cjs').experiment()),null,2));
