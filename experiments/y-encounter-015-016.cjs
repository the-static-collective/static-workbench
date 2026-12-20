'use strict';
// CARP 015 + 016 — engrafted comma, then treasure question. Run with node.
function experiment(){
 const assert=(v,m)=>{if(!v)throw Error(m)},copy=x=>JSON.parse(JSON.stringify(x)),freeze=x=>{if(x&&typeof x==="object"&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x)}return x};
 const n=6,projection=[0,0,0,1,1,1],scope="engraftment/6/v1",dictionary="punctuation/v1";
 const E=Array.from({length:n},(_,a)=>Array.from({length:n-a-1},(_,j)=>[a,a+j+1])).flat();
 const seed=freeze({A:{type:"component-partition",projection},B:{type:"one-beacon-per-component"}});
 function components(es){const adj=Array.from({length:n},()=>[]);for(const [a,b] of es){adj[a].push(b);adj[b].push(a)}const labels=Array(n).fill(-1);let k=0;for(let i=0;i<n;i++)if(labels[i]===-1){labels[i]=k++;const q=[i];for(let j=0;j<q.length;j++)for(const v of adj[q[j]])if(labels[v]===-1){labels[v]=labels[i];q.push(v)}}return labels}
 function distill(body){const {edges,beacons}=body,labels=components(edges);const A=labels.every((x,i)=>labels.every((y,j)=>(x===y)===(projection[i]===projection[j])));const B=beacons.length===2&&new Set(beacons).size===2&&beacons.every(b=>Number.isInteger(b)&&b>=0&&b<n)&&new Set(labels).size===2&&new Set(beacons.map(b=>labels[b])).size===2;return {A,B,admitted:A&&B}}
 const original={edges:[[0,1],[1,2],[3,4],[4,5]],beacons:[0,3]};
 assert(distill(original).admitted,"original graft invalid");
 const root=freeze({scope,dictionary,seed,body:copy(original),open:true,conditions:[],pending:[],trace:[{op:",",kind:"engraft",warrant:distill(original)}]});
 const refuse=(state,reason,extra={})=>freeze({status:"refused",reason,state,...extra});
 const contextOK=(s,ctx)=>s.scope===scope&&s.dictionary===dictionary&&ctx.scope===scope&&ctx.dictionary===dictionary;
 function branch(s,edgeCount,ctx={scope,dictionary}){if(!s.open)return refuse(s,"closed");if(!contextOK(s,ctx))return refuse(s,"context mismatch");if(!Number.isInteger(edgeCount)||edgeCount<0)return refuse(s,"invalid constraint");return freeze({status:"proposed",state:{...s,pending:[...s.pending,{type:"edge-count",value:edgeCount}],trace:[...s.trace,{op:",",kind:"propose",edgeCount}]}})}
 function close(s){if(s.pending.length)return refuse(s,"unresolved proposal");return freeze({...s,open:false,trace:[...s.trace,{op:".",kind:"close"}]})}
 // Complete search over every simple graph on six labeled vertices and every two-beacon subset.
 // Reject topology first, but account for all beacon assignments in the declared universe.
 function census(){
  const byCount={},allGraphs=2**E.length,beaconPairs=E;let topologyOK=0,solutions=0;
  for(let mask=0;mask<allGraphs;mask++){const edges=E.filter((_,i)=>mask>>i&1),labels=components(edges);
   if(!labels.every((x,i)=>labels.every((y,j)=>(x===y)===(projection[i]===projection[j]))))continue;
   topologyOK++;
   for(const beacons of beaconPairs){const body={edges,beacons};if(!distill(body).admitted)continue;solutions++;const row=byCount[edges.length]??={count:0,witness:copy(body)};row.count++}
  }
  return freeze({graphs:allGraphs,beaconSubsets:beaconPairs.length,universe:allGraphs*beaconPairs.length,topologyOK,solutions,byCount});
 }
 const audit=census();
 function question(s,ctx={scope,dictionary}){if(!s.open)return refuse(s,"closed");if(!contextOK(s,ctx))return refuse(s,"context mismatch");const requirements=[...s.conditions,...s.pending],counts=[...new Set(requirements.map(x=>x.value))];const row=counts.length===1?audit.byCount[counts[0]]:counts.length===0?{count:audit.solutions,witness:original}:null;
  const receipt={op:"?",requirements,universe:audit.universe,solutions:row?.count??0,scope,method:"exhaustive census, fixed ancestry projection and two distinct beacons"};
  if(!row)return freeze({status:"unsatisfiable-in-declared-world",state:s,receipt});
  assert(distill(row.witness).admitted&&requirements.every(c=>row.witness.edges.length===c.value),"invalid witness");
  return freeze({status:"witnessed",receipt,state:{...s,body:copy(row.witness),conditions:requirements,pending:[],trace:[...s.trace,receipt,{op:",",kind:"carry",warrant:distill(row.witness)}]}});
 }
 const checks=[],check=(name,v)=>{assert(v,name);checks.push(name)};
 const b5=branch(root,5).state,b6=branch(root,6).state,q5=question(b5),q6=question(b6),q7=question(branch(root,7).state),conflict=question(branch(q5.state,6).state);
 check("census counts",audit.universe===491520&&audit.topologyOK===16&&audit.solutions===144&&audit.byCount[4].count===81&&audit.byCount[5].count===54&&audit.byCount[6].count===9);
 check("branches preserve original body and seeds",root.body.edges.length===4&&root.pending.length===0&&q5.state.seed===root.seed&&q6.state.seed===root.seed);
 check("independent witnesses",q5.status==="witnessed"&&q6.status==="witnessed"&&q5.state.body.edges.length===5&&q6.state.body.edges.length===6);
 check("both seed decoders pass",distill(q5.state.body).admitted&&distill(q6.state.body).admitted);
 check("empty search does not mutate the proposal",q7.status==="unsatisfiable-in-declared-world"&&q7.receipt.solutions===0&&q7.state.body.edges.length===4);
 check("admitted constraints cannot be silently replaced",conflict.status==="unsatisfiable-in-declared-world"&&conflict.state.body.edges.length===5);
 check("pending proposal cannot close",close(b5).status==="refused");
 check("closed state refuses question and branch",question(close(q5.state)).reason==="closed"&&branch(close(q5.state),6).reason==="closed");
 check("scope and dictionary guard",question(b5,{scope,dictionary:"v2"}).reason==="context mismatch");
 check("immutable history and deterministic replay",Object.isFrozen(root.body.edges[0])&&Object.isFrozen(q5.state.trace)&&JSON.stringify(question(b5))===JSON.stringify(q5));
 check("same number of components, wrong ancestry refused",!distill({edges:[[0,3],[3,4],[1,2],[2,5]],beacons:[0,1]}).A);
 check("correct ancestry but duplicate beacon class refused",distill({edges:original.edges,beacons:[0,1]}).A&&!distill({edges:original.edges,beacons:[0,1]}).B);
 return {checks,comma:{root:{edges:root.body.edges.length,seed:root.seed,open:root.open},branches:[{condition:5,body:q5.state.body,trace:q5.state.trace},{condition:6,body:q6.state.body,trace:q6.state.trace}]},question:{census:audit,impossible:q7.receipt,conflicting:conflict.receipt},executionAuthorized:false,limits:"Authored finite graph grammar, fixed labeled ancestry, exactly two distinct beacons, explicit edge-count predicates. The two seeds are coupled constraints, not proved independent. The comma and question are integrated in this specimen, not the production Terminal or prior 010 runtime. Receipts are local data, not authenticated authority. The census rules out solutions only within the stated finite world."};
}
module.exports={experiment};
if(require.main===module)console.log(JSON.stringify(experiment(),null,2));
