#!/usr/bin/env node
'use strict';
// Host-owned adapter: the caller supplies receipt DATA and one configured local
// checkout. Only the exact existing JAR-VIS/MOTIF bridge is imported.
const fs=require('node:fs/promises'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const {createHash}=require('node:crypto');
const L=require('../static_workbench/web/living-lexicon.js');
const PIN='20f5635d1a77956ff2d8b54398b4c25683a7b920';
const MOTIF='139b59d22414659d75c7ffebe9e75cbd01c25925';
const FILES={
 'src/motif-spine.mjs':'02e28afc39835de76aedc3a00be0606e314d7d6d',
 'integrations/motif-spine/bridge.py':'fe09af83d5ce94c9f88170b2faf8fd2f8de9fbf3',
 'integrations/motif-spine/reason_spine.py':'e8038ab4504523f6b15ace567d1a22b36583caff'
};
const digest=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex');
async function verifyCheckout(root){
 root=await fs.realpath(root);
 for(const [relative,expected] of Object.entries(FILES)){
  const file=path.join(root,relative);
  if(await fs.realpath(file)!==file)throw Error('Pinned bridge path must not use symbolic links.');
  const bytes=await fs.readFile(file);
  const actual=createHash('sha1').update(Buffer.from('blob '+bytes.length+'\0')).update(bytes).digest('hex');
  if(actual!==expected)throw Error('Pinned JAR-VIS bridge source differs from its recorded Git blob.');
 }
 return root;
}
async function reason(payload,root){
 if(!payload||typeof payload!=='object'||Array.isArray(payload)||Object.keys(payload).sort().join(',')!=='current,previous')throw Error('Supply only current and previous completed receipts.');
 const model=L.reasoningCase(payload.current,payload.previous);
 root=await verifyCheckout(root);
 const owner=await import(pathToFileURL(path.join(root,'src/motif-spine.mjs')).href);
 const native=await owner.runMotifSpine(model.case,{action:'analyze'});
 if(native?.schema!=='jarvis.motif-spine-local/v1'||native.method!=='ORIGINAL_MOTIF_MAIN_CODE'||native.externalEffects!==false||native.results?.schema!=='motif.reason-spine/v1'||native.source?.sourceCommit!==MOTIF||native.source?.localSourceVerified!==true)throw Error('Unexpected original reasoning bridge result.');
 const probe=native.results.next_probe?.id;
 if(probe&&!Object.hasOwn(model.checks,probe))throw Error('Unknown suggested probe.');
 const suggestion=probe?model.checks[probe]:'No additional check is suggested for this manifest comparison.';
 const output={
  schema:'static.human-terminal-reasoning/v1',status:'complete',
  route:{adapter:'workbench.collection-comparison/v1',jarvisCommit:PIN,motifCommit:MOTIF,method:native.method,gitBlobs:FILES},
  receiptDigests:[digest(model.current),digest(model.previous)],caseDigest:digest(model.case),
  facts:model.facts,assumptions:model.assumptions,case:model.case,
  suggestion,explanation:'Selected by the original MOTIF information-gain policy using authored possibilities and declared relative costs. Manifest facts describe supplied records; they do not establish why files changed.',
  nativeResult:native.results,externalEffects:false
 };
 L.readReasoning(output);
 return output;
}
async function main(argv){
 if(argv.length!==1)throw Error('Usage: node scripts/human-terminal-reason.cjs LOCAL_JARVIS_CHECKOUT (JSON receipts on stdin)');
 const parts=[];let size=0;
 for await(const part of process.stdin){size+=part.length;if(size>32*1024*1024)throw Error('Receipt request exceeds 32 MiB.');parts.push(part);}
 const payload=JSON.parse(Buffer.concat(parts).toString('utf8'));
 process.stdout.write(JSON.stringify(await reason(payload,argv[0]))+'\n');
}
if(require.main===module)main(process.argv.slice(2)).catch(()=>{process.stderr.write('Local reasoning unavailable or receipt/source validation failed.\n');process.exitCode=2;});
module.exports={reason,verifyCheckout,PIN,FILES};
