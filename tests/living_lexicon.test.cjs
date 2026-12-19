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
