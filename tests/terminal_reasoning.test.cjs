
const test=require('node:test'),assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs/promises'),os=require('node:os');
const L=require('../static_workbench/web/living-lexicon.js');
const {reason,verifyCheckout}=require('../scripts/human-terminal-reason.cjs');
const receipt=(rows)=>({schema:'static.human-terminal-receipt/v1',status:'complete',engine:'fixture',request:'Compare books and suggest the next check',completedAt:'2026-12-20T12:00:00Z',scope:'books',exclude:[],manifest:rows});
const row=(path,letter='a')=>({path,size:1,sha256:letter.repeat(64)});
test('case construction keeps observations separate and prioritizes missing content deterministically',()=>{
 const before=receipt([row('z.epub'),row('a.epub'),row('edit.epub')]);
 const after=receipt([row('edit.epub','b'),row('new.epub')]);
 const p=L.reasoningCase(after,before);
 assert.equal(p.facts.category,'missing');assert.equal(p.facts.focus,'a.epub');
 assert.equal(p.facts.counts.changed,1);assert.deepEqual(p.case.reports,[]);
 assert.equal(p.assumptions.hypotheses,'AUTHORED_POSSIBILITIES_NOT_OBSERVATIONS');
 const reversed=L.reasoningCase(receipt([...after.manifest].reverse()),receipt([...before.manifest].reverse()));
 assert.deepEqual(p,reversed);
});
test('changed, added and unchanged cases stay finite; incompatible and malformed inputs refuse',()=>{
 assert.equal(L.reasoningCase(receipt([row('a.epub','b')]),receipt([row('a.epub')])).facts.category,'changed');
 assert.equal(L.reasoningCase(receipt([row('a.epub')]),receipt([])).facts.category,'added');
 assert.equal(L.reasoningCase(receipt([]),receipt([])).case.tests.length,0);
 assert.throws(()=>L.reasoningCase({...receipt([]),scope:'files'},receipt([])));
 assert.throws(()=>L.reasoningCase(receipt([row('../escape')]),receipt([])));
 assert.throws(()=>L.readReasoning({schema:'static.human-terminal-reasoning/v1',suggestion:'pretend'}));
});
test('source verification fails for missing or unpinned donors before importing code',async()=>{
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'terminal-donor-'));
 try{await assert.rejects(verifyCheckout(dir));await assert.rejects(reason({current:receipt([]),previous:receipt([]),command:'arbitrary'},dir));}
 finally{await fs.rm(dir,{recursive:true,force:true});}
});
test('real pinned JAR-VIS and original MOTIF return a labeled suggestion and source receipt',{skip:!process.env.TERMINAL_JARVIS_TEST_ROOT},async()=>{
 const root=process.env.TERMINAL_JARVIS_TEST_ROOT;
 const result=await reason({current:receipt([row('new.epub')]),previous:receipt([row('old.epub')])},root);
 assert.equal(result.status,'complete');assert.equal(result.externalEffects,false);
 assert.equal(result.nativeResult.schema,'motif.reason-spine/v1');
 assert.equal(result.route.jarvisCommit,'20f5635d1a77956ff2d8b54398b4c25683a7b920');
 assert.equal(result.nativeResult.next_probe.id,'coverage');
 assert.match(result.suggestion,/selected folder/);
 assert.equal(result.facts.counts.missingFromPrimary,1);
 assert.equal(result.receiptDigests.length,2);
 L.readReasoning(result);
 const clean=await reason({current:receipt([row('same.epub')]),previous:receipt([row('same.epub')])},root);
 assert.equal(clean.nativeResult.next_probe,null);
});

test('changed pinned source is refused before kernel execution',{skip:!process.env.TERMINAL_JARVIS_TEST_ROOT},async()=>{
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'terminal-modified-donor-'));
 try{
  const {FILES}=require('../scripts/human-terminal-reason.cjs');
  for(const name of Object.keys(FILES)){
   const dest=path.join(dir,name);await fs.mkdir(path.dirname(dest),{recursive:true});
   await fs.copyFile(path.join(process.env.TERMINAL_JARVIS_TEST_ROOT,name),dest);
  }
  await fs.appendFile(path.join(dir,'integrations/motif-spine/reason_spine.py'),'\n# changed\n');
  await assert.rejects(reason({current:receipt([]),previous:receipt([])},dir),/differs/);
 }finally{await fs.rm(dir,{recursive:true,force:true});}
});

test('UI sends only receipts to the loopback host and preserves the native reasoning annotation',{skip:!process.env.TERMINAL_JARVIS_TEST_ROOT},async()=>{
 class El{
  constructor(tag){this.tag=tag;this.children=[];this.handlers={};this.files=[];this.value='';this.textContent='';}
  append(...nodes){this.children.push(...nodes);}replaceChildren(...nodes){this.children=[...nodes];}
  setAttribute(k,v){this[k]=v;}addEventListener(k,f){(this.handlers[k]??=[]).push(f);}
  async emit(k){for(const f of this.handlers[k]||[])await f();}click(){return this.emit('click');}
 }
 const document={createElement:t=>new El(t)},host=new El('main'),input=new El('textarea'),module={exports:{}};
 const crypto=require('node:crypto').webcrypto,source=await fs.readFile(path.join(__dirname,'../static_workbench/web/living-lexicon.js'),'utf8');
 const requests=[];let downloaded;
 const fetch=async(url,options)=>{
  requests.push({url,options});
  if(url==='/api/bootstrap')return {ok:true,json:async()=>({session_token:'test-local-session'})};
  assert.equal(url,'/api/human-terminal/reason');assert.equal(options.headers['x-workbench-session'],'test-local-session');
  return {ok:true,json:async()=>reason(JSON.parse(options.body),process.env.TERMINAL_JARVIS_TEST_ROOT)};
 };
 const urls={createObjectURL:blob=>{downloaded=JSON.parse(blob.parts[0]);return 'blob:fixture';},revokeObjectURL:()=>{}};
 class Blob{constructor(parts){this.parts=parts;}}
 new Function('module','document','globalThis','fetch','crypto','AbortController','URL','Blob','setTimeout',source)(module,document,{crypto,location:{protocol:'http:',hostname:'127.0.0.1'}},fetch,crypto,AbortController,urls,Blob,fn=>fn());
 module.exports.mount(host,input);
 const all=()=>{const nodes=[];function visit(el){nodes.push(el);for(const child of el.children)visit(child);}visit(host);return nodes;};
 const button=text=>all().find(el=>el.tag==='button'&&el.textContent===text);
 const [primary,,importer]=all().filter(el=>el.tag==='input'&&el.type==='file');
 importer.files=[{size:100,text:async()=>JSON.stringify(receipt([row('old.epub')]))}];await importer.emit('change');
 primary.files=[{name:'new.epub',size:1,arrayBuffer:async()=>Uint8Array.of(1).buffer}];await primary.emit('change');
 await button('Run locally').click();await button('Suggest next check locally').click();
 assert.equal(requests.length,2);assert.deepEqual(Object.keys(JSON.parse(requests[1].options.body)).sort(),['current','previous']);
 assert.equal(all().some(el=>el.textContent==='Suggested next check'),true);
 await button('Download receipt / result').click();
 assert.equal(downloaded.reasoning.route.method,'ORIGINAL_MOTIF_MAIN_CODE');
 assert.equal(downloaded.reasoning.nativeResult.next_probe.id,'coverage');
 importer.files=[{size:100,text:async()=>JSON.stringify(downloaded)}];await importer.emit('change');
 assert.equal(all().some(el=>el.textContent==='Saved reasoning note (unverified record)'),true);
});
