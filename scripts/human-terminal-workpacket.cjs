#!/usr/bin/env node
'use strict';
const fs=require('node:fs/promises'),path=require('node:path');
const {pathToFileURL}=require('node:url'),{createHash}=require('node:crypto');
const L=require('../static_workbench/web/living-lexicon.js');
const PIN='f35e68e68fa23b7ed61b5a984d3709148ec372aa';
const FILES={
 'src/motif-goal-workpacket.mjs':'7e46c1962979e503d560d4e99fb0a6fee504744a',
 'src/motif-composable-goals.mjs':'d057d9e3580878f6d587d532ebc6e30d7c3392b9',
 'src/motif-goal-examples.mjs':'5b29647198d632461799321f42da9c04c397328b',
 'src/motif-human-goal.mjs':'a5530aad0ed4146add3658313bba0cd6a64816fa'
};
const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
async function verifyRenderer(root){
 root=await fs.realpath(root);
 for(const [name,expected] of Object.entries(FILES)){
  const file=path.join(root,name);if(await fs.realpath(file)!==file)throw Error('Renderer path must not use symbolic links.');
  const raw=await fs.readFile(file),blob=createHash('sha1').update(Buffer.from('blob '+raw.length+'\0')).update(raw).digest('hex');
  if(blob!==expected)throw Error('Pinned work-packet renderer differs from original source.');
 }return root;
}
async function workpacket(payload,root){
 if(!payload||Object.keys(payload).join(',')!=='worksheet')throw Error('Supply only a worksheet.');
 const worksheet=L.readWorksheet(payload.worksheet);
 const contractId=digest({goal:worksheet.goal,current:worksheet.current,previous:worksheet.previous});
 root=await verifyRenderer(root);
 const donor=await import(pathToFileURL(path.join(root,'src/motif-goal-workpacket.mjs')).href);
 // Use the existing pure renderer. Its domain-specific goal interpreter is
 // deliberately not invoked for an unsupported collection domain.
 const rendered=donor.renderWorkSpec(L.worksheetSpec(worksheet,contractId));
 const artifacts=rendered.filter(a=>['checklist','csv_tracker','html_workpage'].includes(a.kind)).map(a=>{
  const content=a.content+(a.kind==='csv_tracker'?L.worksheetCsv(worksheet):'');
  return {...a,file_name:'collection-'+worksheet.goal.id+'-'+a.kind+'.'+(a.kind==='checklist'?'txt':a.kind==='csv_tracker'?'csv':'html'),content,bytes:Buffer.byteLength(content),sha256:createHash('sha256').update(content).digest('hex')};
 });
 const result={schema:'static.collection-workpacket/v1',goal:worksheet.goal,contractId,worksheetDigest:digest(worksheet),assessment:worksheet.assessment,review:L.worksheetStatus(worksheet),artifacts,renderer:{repository:'the-static-collective/JAR-VIS',commit:PIN,path:'src/motif-goal-workpacket.mjs',gitBlobs:FILES},externalEffects:false,independentlyVerified:false};
 if(Buffer.byteLength(JSON.stringify(result))>16*1024*1024)throw Error('Rendered packet exceeds 16 MiB.');
 return result;
}
async function main(argv){
 if(argv.length!==1)throw Error('Supply configured JAR-VIS renderer directory.');
 const chunks=[];let size=0;
 for await(const chunk of process.stdin){size+=chunk.length;if(size>32*1024*1024)throw Error('Worksheet exceeds request limit.');chunks.push(chunk);}
 process.stdout.write(JSON.stringify(await workpacket(JSON.parse(Buffer.concat(chunks).toString('utf8')),argv[0]))+'\n');
}
if(require.main===module)main(process.argv.slice(2)).catch(()=>{process.stderr.write('Collection work-packet source or worksheet unavailable.\n');process.exitCode=2;});
module.exports={workpacket,verifyRenderer,FILES,PIN};
