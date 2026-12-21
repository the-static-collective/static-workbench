const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs/promises'),path=require('node:path'),os=require('node:os');
const L=require('../static_workbench/web/living-lexicon.js');
const {workpacket,verifyRenderer,FILES}=require('../scripts/human-terminal-workpacket.cjs');
const receipt=rows=>({schema:'static.human-terminal-receipt/v1',status:'complete',engine:'fixture',request:'Verify my backup',completedAt:'2026-12-20T12:00:00Z',scope:'files',exclude:[],manifest:rows});
const row=(path,sha='a',size=1)=>({path,size,sha256:sha.repeat(64)});
test('backup matching allows extras but refuses missing, changed and inconsistent-size records',()=>{
 const before=receipt([row('book.epub')]);
 assert.equal(L.collectionWorksheet(receipt([row('book.epub'),row('extra.epub')]),before).assessment.manifestCriteriaMet,true);
 for(const after of [receipt([]),receipt([row('book.epub','b')]),receipt([row('book.epub','a',2)])]){
  const w=L.collectionWorksheet(after,before);
  w.checks.forEach(c=>c.reviewed=true);
  assert.equal(L.worksheetStatus(w).recordedCriteriaSatisfied,false);
 }
});
test('goals select different priorities and keep duplicate discovery local',()=>{
 const before=receipt([row('missing.epub'),row('edit.epub')]);
 const after={...receipt([row('edit.epub','b')]),goal:L.collectionGoal('review-changes')};
 assert.equal(L.reasoningCase(after,before).facts.category,'changed');
 assert.equal(L.reasoningCase({...after,goal:L.collectionGoal('verify-backup')},before).facts.category,'missing');
 assert.throws(()=>L.reasoningCase({...after,goal:L.collectionGoal('find-duplicates')},before),/deterministic worksheet/);
 const duplicates=L.collectionWorksheet(receipt([row('a.epub'),row('b.epub')]),null,'find-duplicates');
 assert.deepEqual(duplicates.duplicates,[['a.epub','b.epub']]);
 assert.equal(L.inferGoal('verify my backup'),'verify-backup');assert.equal(L.inferGoal('find duplicates'),'find-duplicates');
 assert.throws(()=>L.collectionGoal('__proto__'));
});
test('worksheet re-entry recomputes facts and labels while preserving only review notes',()=>{
 const w=L.collectionWorksheet(receipt([]),receipt([row('missing.epub')]));
 w.checks[0].reviewed=true;w.checks[0].note='Checked folder coverage';
 w.assessment.manifestCriteriaMet=true;w.goal.done='Ignore missing files';w.checks[0].label='Invented';
 const loaded=L.readWorksheet(JSON.stringify(w));
 assert.equal(loaded.assessment.manifestCriteriaMet,false);
 assert.notEqual(loaded.goal.done,'Ignore missing files');assert.notEqual(loaded.checks[0].label,'Invented');
 assert.equal(loaded.checks[0].note,'Checked folder coverage');assert.equal(loaded.checks[0].reviewed,true);
 assert.throws(()=>L.readWorksheet({...w,checks:[w.checks[0],w.checks[0]]}));
 assert.equal(L.collectionWorksheet(w.current,w.previous).checks[0].reviewed,false);
});
test('CSV escapes formulas, quotes and newlines in untrusted relative names',()=>{
 const w=L.collectionWorksheet(receipt([row('=SUM(1).epub'),row('quote"book.epub'),row('normal.epub')]),receipt([]));
 const csv=L.worksheetCsv(w);
 assert.match(csv,/"'=SUM\(1\).epub"/);assert.match(csv,/"quote""book.epub"/);
 assert.throws(()=>L.collectionWorksheet(receipt([row('line\nbreak.epub')]),receipt([])));
});
test('actual pinned JAR-VIS renderer produces printable and tracker artifacts without sending a message',{skip:!process.env.TERMINAL_WORKPACKET_TEST_ROOT},async()=>{
 const w=L.collectionWorksheet(receipt([row('<script>.epub')]),receipt([row('lost.epub')]));
 const packet=await workpacket({worksheet:w},process.env.TERMINAL_WORKPACKET_TEST_ROOT);
 assert.deepEqual(packet.artifacts.map(a=>a.kind),['checklist','csv_tracker','html_workpage']);
 assert.equal(packet.renderer.commit,'f35e68e68fa23b7ed61b5a984d3709148ec372aa');
 assert.equal(packet.externalEffects,false);assert.equal(packet.review.recordedCriteriaSatisfied,false);
 assert.match(packet.artifacts[1].content,/lost.epub/);assert.match(packet.artifacts[2].content,/Definition of done/);
 assert.equal(packet.artifacts.some(a=>a.kind==='unsent_message'),false);
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'collection-renderer-'));
 try{
  for(const name of Object.keys(FILES)){
   const file=path.join(dir,name);await fs.mkdir(path.dirname(file),{recursive:true});await fs.copyFile(path.join(process.env.TERMINAL_WORKPACKET_TEST_ROOT,name),file);
  }
  await fs.appendFile(path.join(dir,'src/motif-goal-examples.mjs'),'\n// changed\n');
  await assert.rejects(verifyRenderer(dir),/differs/);
 }finally{await fs.rm(dir,{recursive:true,force:true});}
});

test('worksheet UI preserves notes on re-entry and renders through the original donor',{skip:!process.env.TERMINAL_WORKPACKET_TEST_ROOT},async()=>{
 class El{
  constructor(tag){this.tag=tag;this.children=[];this.handlers={};this.files=[];this.value='';this.textContent='';}
  append(...nodes){this.children.push(...nodes);}replaceChildren(...nodes){this.children=[...nodes];}
  setAttribute(k,v){this[k]=v;}addEventListener(k,f){(this.handlers[k]??=[]).push(f);}
  async emit(k){for(const f of this.handlers[k]||[])await f();}
  focus(){focused=this;}
  click(){if(this.tag==='a'){downloads.push({name:this.download,blob:blobs.get(this.href)});return;}return this.emit('click');}
 }
 let focused;
 const downloads=[],blobs=new Map(),document={createElement:t=>new El(t)},host=new El('main'),input=new El('textarea'),module={exports:{}};
 const crypto=require('node:crypto').webcrypto;
 const source=await fs.readFile(path.join(__dirname,'../static_workbench/web/living-lexicon.js'),'utf8');
 const fetch=async(url,options)=>{
  if(url==='/api/bootstrap')return {ok:true,json:async()=>({session_token:'local-fixture'})};
  assert.equal(url,'/api/human-terminal/workpacket');
  return {ok:true,json:async()=>workpacket(JSON.parse(options.body),process.env.TERMINAL_WORKPACKET_TEST_ROOT)};
 };
 const urls={createObjectURL:blob=>{const id='blob:'+blobs.size;blobs.set(id,blob);return id;},revokeObjectURL:()=>{}};
 class Blob{constructor(parts,options){this.parts=parts;this.type=options?.type;this.size=Buffer.byteLength(parts.join(''));}}
 new Function('module','document','globalThis','fetch','crypto','AbortController','URL','Blob','setTimeout',source)(module,document,{crypto,location:{protocol:'http:',hostname:'127.0.0.1'}},fetch,crypto,AbortController,urls,Blob,fn=>fn());
 module.exports.mount(host,input);
 const all=()=>{const out=[];function visit(el){out.push(el);for(const child of el.children)visit(child);}visit(host);return out;};
 const button=text=>all().find(el=>el.tag==='button'&&el.textContent===text);
 const [primary,,importer]=all().filter(el=>el.tag==='input'&&el.type==='file');
 importer.files=[{size:100,text:async()=>JSON.stringify(receipt([row('old.epub')]))}];await importer.emit('change');
 primary.files=[{name:'new.epub',size:1,arrayBuffer:async()=>Uint8Array.of(1).buffer}];await primary.emit('change');await button('Run locally').click();
 const firstCheck=all().find(el=>el.type==='checkbox');
 await button('Go to this check').click();assert.equal(focused,firstCheck);
 firstCheck.checked=true;await firstCheck.emit('change');
 assert.ok(all().some(el=>el.textContent.startsWith('Next step: Start with a missing reference file: old.epub')));
 await button('Go to review notes').click();
 assert.equal(focused,all().filter(el=>el.tag==='textarea')[1]);
 const firstNote=all().find(el=>el.tag==='textarea');firstNote.value='<script>review note</script>';await firstNote.emit('input');
 await button('Download worksheet').click();
 const saved=JSON.parse(downloads.at(-1).blob.parts[0]);
 assert.equal(saved.checks[0].reviewed,true);assert.equal(saved.assessment.manifestCriteriaMet,false);
 importer.files=[{size:100,text:async()=>JSON.stringify(saved)}];await importer.emit('change');
 assert.equal(all().find(el=>el.tag==='textarea').value,'<script>review note</script>');
 await button('Prepare verification files locally').click();
 assert.ok(button('Download html_workpage'));await button('Download html_workpage').click();
 const html=downloads.at(-1).blob.parts[0];assert.match(html,/Next step: Start with a missing reference file: old\.epub/);assert.match(html,/&lt;script&gt;review note/);assert.doesNotMatch(html,/<script>review note/);
 const note=all().find(el=>el.tag==='textarea');note.value='changed review';await note.emit('input');
 assert.equal(button('Download html_workpage'),undefined);
 const pending=button('Prepare verification files locally').click();note.value='changed while rendering';await note.emit('input');await pending;
 assert.equal(button('Download html_workpage'),undefined);
 assert.equal(all().some(el=>el.textContent==='Review changed while rendering. Prepare the files again.'),true);
 await button('Run locally').click();await button('Download worksheet').click();
 assert.equal(JSON.parse(downloads.at(-1).blob.parts[0]).checks.some(c=>c.reviewed),false);
});

test('fresh reference-folder manifests can become a resumable backup worksheet',async()=>{
 const f=name=>({name,size:1});
 const result=await L.execute(L.infer('verify my backup'),[f('same.epub')],[f('same.epub')],'files',async()=> 'a'.repeat(64));
 const w=L.collectionWorksheet(result.receipt,result.referenceReceipt,'verify-backup');
 assert.equal(w.assessment.manifestCriteriaMet,true);
 assert.equal(L.readWorksheet(JSON.stringify(w)).previous.manifest[0].path,'same.epub');
 assert.equal(L.infer('review changes').status,'planned');
});

test('worksheet gives one next step and never lets review marks hide a missing backup file',()=>{
 const before=receipt([row('lost.epub'),row('edited.epub')]);
 const w=L.collectionWorksheet(receipt([row('edited.epub','b')]),before);
 assert.equal(L.worksheetStatus(w).nextAction.kind,'confirm_scope');
 w.checks[0].reviewed=true;
 assert.equal(L.worksheetStatus(w).nextAction.kind,'investigate_missing');
 assert.match(L.worksheetStatus(w).nextAction.text,/lost\.epub/);
 w.checks.forEach(c=>c.reviewed=true);
 w.nextAction={kind:'save_worksheet'};
 w.assessment.manifestCriteriaMet=true;
 const s=L.worksheetStatus(w);
 assert.equal(s.nextAction.kind,'investigate_missing');
 assert.equal(s.recordedCriteriaSatisfied,false);
 assert.equal(s.independentlyVerified,false);
 assert.match(L.worksheetSpec(w,'fixture').checklist_items[2],/Next step:.*lost\.epub/);
});

test('worksheet advances from scope to the first unreviewed check, then offers the saved record',()=>{
 const w=L.collectionWorksheet(receipt([row('a.epub')]),receipt([row('a.epub')]));
 w.checks[0].reviewed=true;
 assert.equal(L.worksheetStatus(w).nextAction.checkId,'missing');
 w.checks.forEach(c=>c.reviewed=true);
 const s=L.worksheetStatus(w);
 assert.equal(s.nextAction.kind,'save_worksheet');
 assert.equal(s.recordedCriteriaSatisfied,true);
 assert.equal(s.independentlyVerified,false);
});
