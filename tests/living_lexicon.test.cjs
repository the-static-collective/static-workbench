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

test('editable scope and a narrow exclusion preserve the original intention',()=>{
 const p=L.infer('find duplicate books except PDFs');
 assert.equal(p.raw,'find duplicate books except PDFs');assert.equal(p.status,'planned');assert.deepEqual(p.exclude,['pdf']);
 assert.equal(L.infer('delete duplicate books except PDFs').status,'clarify');
 assert.equal(L.infer('find duplicates except important books').status,'clarify');
});
const fixture=(name,body='a',size=body.length)=>({name,size,body});
const fixtureDigest=async file=>(file.body==='a'?'a':file.body==='b'?'b':'c').repeat(64);
test('receipt roundtrip supports a changed collection with explicit exclusions',async()=>{
 const plan=L.infer('find duplicate books except PDFs');
 const first=await L.execute(plan,[fixture('one.epub'),fixture('two.epub'),fixture('skip.pdf')],[],'books',fixtureDigest);
 assert.deepEqual(first.duplicates,[['one.epub','two.epub']]);assert.equal(first.selection.excluded,1);
 const receipt=L.readReceipt(JSON.stringify(first.receipt));
 const next=await L.execute(L.infer('duplicates and compare'),[fixture('one.epub','b'),fixture('new.epub')],[],'books',fixtureDigest,{exclude:['pdf'],baseline:receipt});
 assert.deepEqual(next.comparison.changed,['one.epub']);assert.deepEqual(next.comparison.onlyInPrimary,['new.epub']);assert.deepEqual(next.comparison.missingFromPrimary,['two.epub']);
 assert.equal(next.receipt.baseline.completedAt,receipt.completedAt);
 await assert.rejects(()=>L.execute(L.infer('compare'),[fixture('one.epub')],[],'files',fixtureDigest,{baseline:receipt}));
});
test('preflight refuses empty selections, invalid filters, paths and limits before digesting',async()=>{
 let calls=0;const digest=async f=>{calls++;return fixtureDigest(f);};
 await assert.rejects(()=>L.execute(L.infer('duplicates'),[fixture('huge.pdf','a',33*1024*1024)],[],'files',digest));
 await assert.rejects(()=>L.execute(L.infer('duplicates books'),[fixture('cover.png')],[],'books',digest));
 await assert.rejects(()=>L.execute(L.infer('duplicates'),[fixture('../escape.pdf')],[],'files',digest));
 assert.throws(()=>L.selectFiles([fixture('one.pdf')],'unknown'));
 assert.throws(()=>L.selectFiles([fixture('one.pdf')],'files',['../pdf']));
 assert.equal(calls,0);
});
test('cancellation during a digest or after yielding never returns a completed receipt',async()=>{
 const signal={aborted:false},progress=[];
 await assert.rejects(()=>L.execute(L.infer('duplicates'),[fixture('one.pdf'),fixture('two.pdf')],[],'files',async f=>{signal.aborted=true;return fixtureDigest(f);},{signal,onProgress:p=>progress.push(p)}),{name:'AbortError'});
 assert.equal(progress.length,0);
 signal.aborted=false;
 await assert.rejects(()=>L.execute(L.infer('duplicates'),[fixture('one.pdf')],[],'files',fixtureDigest,{signal,yieldControl:async()=>{signal.aborted=true;}}),{name:'AbortError'});
});
test('progress reports completed files and invalid imported baselines fail closed',async()=>{
 const updates=[],r=await L.execute(L.infer('duplicates'),[fixture('a.pdf'),fixture('b.pdf')],[],'files',fixtureDigest,{onProgress:p=>updates.push(p)});
 assert.deepEqual(updates.map(p=>p.done),[1,2]);assert.equal(updates[1].totalBytes,2);
 const receipt=r.receipt;
 assert.throws(()=>L.readReceipt({...receipt,status:'cancelled'}));
 assert.throws(()=>L.readReceipt({...receipt,manifest:[{path:'../bad',size:1,sha256:'a'.repeat(64)}]}));
 assert.throws(()=>L.readReceipt({...receipt,manifest:[receipt.manifest[0],receipt.manifest[0]]}));
 assert.throws(()=>L.readReceipt({...receipt,manifest:[{...receipt.manifest[0],sha256:'not a digest'}]}));
 const imported=L.readReceipt({...receipt,steps:['delete'],authority:'execute'});
 assert.equal(imported.steps,undefined);assert.equal(imported.authority,undefined);
});


async function checkReturnUI(source,assert){
 class Element{
  constructor(tag){this.tag=tag;this.children=[];this.handlers={};this.files=[];this.value='';this.textContent='';this.disabled=false;}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=[...nodes];}
  setAttribute(name,value){this[name]=value;}
  addEventListener(type,fn){(this.handlers[type]??=[]).push(fn);}
  async emit(type){for(const fn of this.handlers[type]||[])await fn();}
  click(){return this.emit('click');}
 }
 const document={createElement:tag=>new Element(tag)},host=new Element('main'),input=new Element('textarea'),module={exports:{}};
 const crypto={subtle:{digest:async()=>new Uint8Array(32).fill(10).buffer}};
 let downloaded=null;
 const URL={createObjectURL:blob=>{downloaded=JSON.parse(blob.parts[0]);return 'blob:fixture';},revokeObjectURL:()=>{}};
 class Blob{constructor(parts){this.parts=parts;}}
 class AbortController{constructor(){this.signal={aborted:false};}abort(){this.signal.aborted=true;}}
 new Function('module','document','globalThis','crypto','URL','Blob','AbortController','setTimeout',source)(module,document,{crypto},crypto,URL,Blob,AbortController,fn=>{fn();});
 const L=module.exports;
 L.mount(host,input);
 const all=()=>{const out=[];function visit(el){out.push(el);for(const c of el.children)visit(c);}visit(host);return out;};
 const button=text=>all().find(el=>el.tag==='button'&&el.textContent===text);
 const pickers=all().filter(el=>el.tag==='input'&&el.type==='file');
 const [primary,,receiptInput]=pickers;
 input.value='find duplicate books except PDFs';await input.emit('input');
 primary.files=[{name:'<one>.epub',size:1,arrayBuffer:async()=>new Uint8Array([1]).buffer},{name:'two.epub',size:1,arrayBuffer:async()=>new Uint8Array([1]).buffer},{name:'skip.pdf',size:1}];await primary.emit('change');
 assert.equal(button('Run locally').disabled,false);
 const running=button('Run locally').click();
 input.value='count files';await input.emit('input');
 await running;
 assert.equal(downloaded,null);
 assert.equal(all().some(el=>el.textContent==='Group 1 · 2 files'),true);
 assert.equal(all().some(el=>el.textContent==='<one>.epub'),true);
 await button('Download receipt / result').click();
 assert.equal(downloaded.request,'find duplicate books except PDFs');assert.equal(downloaded.scope,'books');assert.deepEqual(downloaded.exclude,['pdf']);
 const saved=downloaded;
 receiptInput.files=[{size:100,text:async()=>JSON.stringify(saved)}];await receiptInput.emit('change');
 assert.equal(input.value,'find duplicates and compare');
 primary.files=[{name:'new.epub',size:1,arrayBuffer:async()=>new Uint8Array([1]).buffer}];await primary.emit('change');
 await button('Run locally').click();
 assert.equal(all().some(el=>el.textContent==='Added since reference · 1'),true);
 assert.equal(all().some(el=>el.textContent==='Missing from current folder · 2'),true);
 await button('Suggest next check locally').click();
 assert.equal(all().some(el=>el.textContent==='Local reasoning is available when this terminal is opened in Workbench.'),true);
 assert.equal(button('Download receipt / result').disabled,false);
 assert.equal(all().some(el=>el.textContent==='Missing from current folder · 2'),true);

 const pending=button('Run locally').click();await button('Cancel').click();await pending;
 assert.equal(button('Download receipt / result').disabled,true);
 assert.equal(all().some(el=>el.textContent==='Cancelled. No completed receipt was created.'),true);
 receiptInput.files=[{size:100,text:async()=>'{"schema":"malformed"}'}];await receiptInput.emit('change');
 assert.equal(all().some(el=>el.textContent.startsWith('Could not open receipt:')),true);
}

test('return loop UI with a minimal DOM and mock crypto',async()=>{await checkReturnUI(require('node:fs').readFileSync(require('node:path').join(__dirname,'../static_workbench/web/living-lexicon.js'),'utf8'),assert);});
