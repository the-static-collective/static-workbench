'use strict';
// CARP 010: comma as typed reusable continuation; period closes the current expression.
function experiment(prior){
 const assert=(x,m)=>{if(!x)throw Error(m)};
 assert(prior.entry.address==="word/semantic-mutation/v1"&&prior.entry.expression==="AND(DZ(G(input)),N(DZ(S(input))))","unexpected prior word");
 const freeze=x=>{if(x&&typeof x==="object"&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x)}return x};
 const copy=x=>JSON.parse(JSON.stringify(x));
 const scope="mutiny-world/v1",version="dictionary/v1";
 const valid=(t,x)=>t==="bit"?x===0||x===1:t==="text"?typeof x==="string":t==="recordpair"?!!x&&["a","b"].every(k=>x[k]&&Number.isSafeInteger(x[k].glyph)&&Number.isSafeInteger(x[k].sense)):false;
 const DZ=([a,b])=>Number(a-b===0);
 const words=freeze({
  MUT:{input:"recordpair",output:"bit",fn:({a,b})=>DZ([a.glyph,b.glyph])*(1-DZ([a.sense,b.sense])),address:prior.entry.address},
  N:{input:"bit",output:"bit",fn:x=>1-x,address:"word/negation/v1"},
  BE:{input:"bit",output:"text",fn:x=>x?"mutation witnessed":"no mutation witnessed",address:"word/report/v1"}
 });
 function seed(value){assert(valid("recordpair",value),"invalid seed");return freeze({scope,version,type:"recordpair",value:copy(value),open:true,trace:[],seed:copy(value)})}
 function step(s,name,punct,context={scope,version}){
  const refusal=reason=>freeze({status:"refused",reason,state:s});
  if(!s.open)return refusal("closed");
  if(s.scope!==scope||s.version!==version||context.scope!==s.scope||context.version!==s.version)return refusal("world or dictionary mismatch");
  if(!Object.hasOwn(words,name))return refusal("unknown word");
  if(punct!==","&&punct!==".")return refusal("unknown punctuation");
  const w=words[name];if(s.type!==w.input||!valid(w.input,s.value))return refusal("type mismatch");
  const value=w.fn(s.value);assert(valid(w.output,value),"output contract");
  const event={word:w.address,inputType:s.type,input:copy(s.value),outputType:w.output,output:copy(value),punctuation:punct};
  return freeze({status:"computed",state:{scope,version,seed:s.seed,type:w.output,value,open:punct===",",trace:[...s.trace,event]}});
 }
 const x={a:{glyph:76,sense:1},b:{glyph:76,sense:2}},y={a:{glyph:76,sense:1},b:{glyph:76,sense:1}};
 const checks=[],check=(name,fn)=>{assert(fn(),name);checks.push(name)};
 const root=seed(x),comma=step(root,"MUT",",").state,period=step(root,"MUT",".").state;
 check("same computed result, different continuation authority",()=>comma.value===period.value&&comma.open&&!period.open);
 check("closed expression refuses append",()=>step(period,"N",",").reason==="closed");
 const branchA=step(comma,"BE",".").state,branchB=step(comma,"N",",").state,branchC=step(branchB,"N",".").state;
 check("comma branches independently",()=>branchA.value==="mutation witnessed"&&branchB.value===0&&comma.open&&comma.trace.length===1);
 check("same endpoint, different history",()=>branchC.value===period.value&&branchC.open===period.open&&branchC.trace.length===3&&period.trace.length===1);
 check("incompatible type preserves original state",()=>step(comma,"MUT",",").reason==="type mismatch"&&step(comma,"MUT",",").state===comma);
 check("dictionary change refuses silent reinterpretation",()=>step(comma,"N",",",{scope,version:"dictionary/v2"}).reason==="world or dictionary mismatch");
 check("replay deterministic",()=>JSON.stringify(step(root,"MUT",","))===JSON.stringify(step(root,"MUT",",")));
 check("parent immutable",()=>Object.isFrozen(comma)&&Object.isFrozen(comma.trace)&&Object.isFrozen(comma.trace[0])&&Object.isFrozen(root.value.a));
 check("negative specimen",()=>step(seed(y),"MUT",",").state.value===0);
 check("unknown action refused",()=>step(comma,"EXEC",",").reason==="unknown word");
 return {checks,passed:checks.length,examples:{comma:{value:comma.value,type:comma.type,open:comma.open},period:{value:period.value,type:period.type,open:period.open},branchA:branchA.trace,branchC:branchC.trace},scope,version,executionAuthorized:false,limits:"Pure in-memory interpreter, finite authored words and examples. Continuation is reusable and branchable, not one-shot. World and dictionary checks are local guards, not authenticated authorization. MUT expression is reconstructed from pinned 009 result; BE is a new authored report primitive, not synthesized. No physical light claim."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(require('./y-encounter-009.cjs').experiment(require('./y-encounter-008.cjs').experiment())),null,2));
