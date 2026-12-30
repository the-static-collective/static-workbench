import {readFileSync,writeFileSync,statSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {resolve,join} from 'node:path';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
const require=createRequire(import.meta.url);
const [mode,root,...args]=process.argv.slice(2);
const imported=p=>import(pathToFileURL(resolve(root,p)).href);
const sha=b=>createHash('sha256').update(b).digest('hex');
const blob=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const pretty=x=>console.log(JSON.stringify(x));
const write=(p,x)=>writeFileSync(p,JSON.stringify(x,null,2)+'\n',{flag:'wx'});
if(mode==='lexicon'){
 const h=require(resolve(root,'static_workbench/web/living-lexicon.js'));
 const q=h.infer('find duplicate files');assert.deepEqual(q.steps,['inventory','hash','duplicates']);
 const specimen=[{name:'first.txt',body:'seed'},{name:'second.txt',body:'seed'},{name:'third.txt',body:'stone'}].map(x=>({...x,size:Buffer.byteLength(x.body)}));
 const res=await h.execute(q,specimen,[],'files',async f=>sha(f.body));
 assert.deepEqual(res.duplicates,[['first.txt','second.txt']]);
 assert.equal(h.infer('delete duplicates').status,'clarify');
 pretty({plan:q,result:res,negative:'destructive intent stays clarify'});
}else if(mode==='metadata'){
 const {mergePrivateInventories}=await imported('experiments/lantern-commons-014/provider_inventory_026.mjs');
 const [mfile,sourceRoot,group,path]=args;
 const m=JSON.parse(readFileSync(mfile)),g=m.groups[group],f=g.files.find(x=>x.path===path);
 assert.ok(f&&f.git_blob);
 const entry={provider:'github',id:g.repository+':'+path,title:path.split('/').at(-1),kind:'file',mime:'text/unknown',modifiedAt:'',path:g.repository+'/'+path,summary:'Path metadata only. File contents were not read.',url:'https://github.com/'+g.repository+'/blob/'+g.commit+'/'+path,visibility:'public',level:'metadata'};
 const native=mergePrivateInventories({entries:[entry],coverage:{provider:'github',scope:'selected exact observed source; no OAuth scan',complete:false,reason:'selected path only',pages:0}});
 const bytes=readFileSync(join(sourceRoot,path));assert.equal(f.sha256,sha(bytes));assert.equal(f.git_blob,blob(bytes));
 pretty({native_metadata:native,verified_selected_source:{commit:g.commit,blob:f.git_blob,sha256:sha(bytes),bytes:bytes.length,authority:'none'},metadata_is_not_content:true});
}else if(mode==='seal'||mode==='receive'||mode==='cold'){
 const r=await imported('src/index.ts');
 if(mode==='seal'){
  const [payloadPath,out,origin,recipient]=args;const bytes=readFileSync(payloadPath);
  assert.ok(bytes.length<=65536);const key=await r.generateP256KeyPair();
  const envelope=await r.sealCrossingEnvelope({schema:'relatte.crossing-envelope/v0',protocol_version:'0',source_particular:'particular:carpkey:'+origin,source_world:'world:carpkey:'+origin,source_history_head:null,parents:[],declared_kind:'CARPKEY_BOUNDED_PROGRAM',payload_refs:[{address:'sha256:'+r.sha256Hex(bytes),role:'declarative-program',media_type:'application/json'}],requested_effect:null,capability_ref:null,privacy_policy:null,audience_policy:null,return_address:'world:carpkey:'+recipient,created_at:'2026-12-30T03:15:00.000Z',extensions:{}},key);
  write(out,envelope);pretty({crossing:envelope.crossing_id,payload_sha256:sha(bytes),authority:'none'});
 }else if(mode==='receive'){
  const [receiverRoot,payloadPath,envelopePath,recipient]=args;
  const envelope=JSON.parse(readFileSync(envelopePath)),payload=readFileSync(payloadPath);
  assert.equal(envelope.return_address,'world:carpkey:'+recipient);
  const receiver=await r.LocalReceiver.create(receiverRoot,{world_id:'world:carpkey:'+recipient,receiver_particular:'particular:carpkey:'+recipient,contract_ref:'contract:carpkey/local-hold/v0'});
  await receiver.receive(envelope,'2026-12-30T03:15:01.000Z');await receiver.dispose(envelope.crossing_id,'HOLD','2026-12-30T03:15:02.000Z');
  const receipt=await receiver.verifyPayloadBytes(envelope.crossing_id,payload,'2026-12-30T03:15:03.000Z');
  assert.equal(await r.verifyReceipt(receipt),true);assert.equal(receipt.semantic_effect,'none');assert.deepEqual(receiver.snapshot().admitted,[]);
  pretty({crossing:envelope.crossing_id,receipt,held:receiver.snapshot().held,admitted:receiver.snapshot().admitted});
 }else{
  const [receiverRoot,crossing]=args;const receiver=await r.LocalReceiver.open(receiverRoot);const receipt=receiver.getPayloadCustodyReceipt(crossing);
  assert.equal(await r.verifyReceipt(receipt),true);assert.deepEqual(receiver.snapshot().admitted,[]);pretty({receipt_id:receipt.receipt_id,held:receiver.snapshot().held,admitted:receiver.snapshot().admitted});
 }
}else if(mode==='visual'){
 const {cultivate,fixtureCases,makeFrame,digest}=await imported('src/visual-grammar-030.mjs');
 const [tool]=args;
 const gapBody={schema:'motif.visual-gap.v0',status:'PROVED_ADD_ONLY_GRAMMAR_CANNOT_RELOCATE',scope:'SYNTHETIC_RASTER_ONLY',proof:{invariant:'ADD_ONLY_CANNOT_REMOVE_OLD_RED_PIXELS',old_red_pixels_must_be_cleared:4,new_red_pixels_must_be_filled:4,add_only_never_removes:true,red_mass_conserved:true,fixed_graft029_add_only_insufficient:true},authority:{produce_held_local_source:true,deploy:false,contact_people:false,read_private_images:false},start_rows:makeFrame(1,1),goal_rows:makeFrame(3,1)};
 const result=await cultivate({...gapBody,content_sha256:digest(gapBody)},fixtureCases());
 assert.equal(result.status,'HELD_VISUAL_OPERATOR');assert.equal(result.chosen.mode,'move');assert.equal(sha(result.chosen.source),result.chosen.source_sha256);
 // Only code generated by exact pinned local GRAFT donor is imported, never a parcel's source.
 const {execute}=await import('data:text/javascript;base64,'+Buffer.from(result.chosen.source).toString('base64'));
 const step=(a,b)=>Number(execFileSync(tool,[String(a),String(b)],{timeout:5000,encoding:'utf8'}).trim());
 const pos=step(8,1),neg=step(1,8);assert.equal(pos,1);assert.equal(neg,-1);
 const initial=makeFrame(3,2);const first=execute({rows:initial,delta:[0,pos]});assert.deepEqual(first.frame,makeFrame(3,3));
 const second=execute({rows:first.frame,delta:[neg,0]});assert.deepEqual(second.frame,makeFrame(2,3));
 const edge=execute({rows:makeFrame(0,2),delta:[neg,0]});assert.equal(edge.status,'HOLD_OUTSIDE_IMAGE');
 const obstacle=execute({rows:makeFrame(3,2,{blocks:[[3,4]]}),delta:[0,pos]});assert.equal(obstacle.status,'HOLD_OBSTACLE');
 pretty({native_candidate:result.chosen.mode,generated_sha256:result.chosen.source_sha256,steps:[pos,neg],initial,first:first.frame,second:second.frame,controls:[edge.status,obstacle.status],synthetic_gap_not_actual_MOTIF_proof:true,authority:'none'});
}else throw Error('unknown adapter');
