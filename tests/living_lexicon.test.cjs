const test = require('node:test');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const L = require('../static_workbench/web/living-lexicon.js');
test('implicit aliases, dependency inference and explanation',()=>{
 assert.deepEqual(L.infer('find duplicate books').steps,['inventory','hash','duplicates']);
 assert.equal(L.infer('what is a hash?').status,'help');
 assert.equal(L.infer("don't hash these").status,'clarify');
 assert.equal(L.infer('delete duplicates').status,'clarify');
 assert.equal(L.infer('hashbrown').matches.length,0);
 assert.deepEqual(L.infer('compare these').needs,['files','reference']);
});
test('real SHA-256, duplicate groups and comparisons',async()=>{
 const f=(name,body)=>({name,size:Buffer.byteLength(body),body});
 const digest=async file=>createHash('sha256').update(file.body).digest('hex');
 const r=await L.execute(L.infer('count duplicate books and compare'),[f('a.pdf','same'),f('b.pdf','same'),f('x.txt','new')],[f('a.pdf','same'),f('x.txt','old'),f('missing.pdf','x')],'books',digest);
 assert.equal(r.count,3); assert.deepEqual(r.duplicates,[['a.pdf','b.pdf']]);
 assert.deepEqual(r.comparison.missingFromPrimary,['missing.pdf']);assert.deepEqual(r.comparison.changed,['x.txt']);
 assert.match(r.manifest[0].sha256,/^[a-f0-9]{64}$/);
 await assert.rejects(()=>L.execute(L.infer('delete duplicates'),[f('a.pdf','x')],[],'books',digest));
});

test('ordinary photo wording produces one safe folder-pick step, then a local result',async()=>{
 const p=L.infer('I think I’ve got the same photos in here twice.');
 assert.deepEqual(p.steps,['inventory','hash','duplicates']);
 assert.equal(p.scope,'photos');
 const first=L.firstResponse(p,{digestAvailable:true});
 assert.equal(first.next,'primary');
 assert.match(first.understood,/identical photo files/i);
 assert.match(first.instruction,/choose a folder/i);
 assert.match(first.safety,/nothing will be deleted/i);
 const next=L.firstResponse(p,{hasPrimary:true,digestAvailable:true});
 assert.equal(next.next,'run');
 assert.equal(next.label,'Show identical files');
 const f=(name,body)=>({name,size:Buffer.byteLength(body),body});
 const digest=async file=>createHash('sha256').update(file.body).digest('hex');
 const r=await L.execute(p,[f('a.jpg','photo'),f('b.PNG','photo'),f('not-a-photo.txt','photo')],[],p.scope,digest);
 assert.deepEqual(r.duplicates,[['a.jpg','b.PNG']]);
});

test('first response does not turn unsupported, ambiguous or mutating words into actions',()=>{
 for(const raw of [
  'delete the duplicate photos',
  'same photos twice but do not hash them',
  'are there visually similar photos?',
  'same-looking photos twice',
  'what is a hash?',
 ]){
  const step=L.firstResponse(L.infer(raw),{hasPrimary:true,digestAvailable:true});
  assert.ok(['clarify','help'].includes(step.next),raw);
  assert.ok(step.instruction,raw);
  assert.doesNotMatch(step.instruction,/#(?:inventory|hash|duplicates)/);
 }
});

test('first response surfaces the one missing prerequisite, including browser support',()=>{
 const compare=L.infer('compare these');
 assert.equal(L.firstResponse(compare,{digestAvailable:true}).next,'primary');
 assert.equal(L.firstResponse(compare,{hasPrimary:true,digestAvailable:true}).next,'reference');
 assert.equal(L.firstResponse(compare,{hasPrimary:true,hasReference:true,digestAvailable:true}).next,'run');
 assert.equal(L.firstResponse(compare,{hasPrimary:true,hasReference:true,digestAvailable:false}).next,'blocked');
 assert.equal(L.firstResponse(compare,{busy:true}).next,'wait');
});
