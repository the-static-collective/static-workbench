#!/usr/bin/env node
// Fixed schemas, original quicktype engine. No sample-to-schema inference.
import { createRequire } from 'node:module';
import { pathToFileURL, fileURLToPath } from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
export const PIN='c39af7d303b025280e2668a1b2d29913093593c9';
export function assertLocalRefs(value){
 if(Array.isArray(value))return value.forEach(assertLocalRefs);
 if(value&&typeof value==='object')for(const [key,item] of Object.entries(value)){
  if(key==='$ref'&&(typeof item!=='string'||!item.startsWith('#/')))throw Error('Only local schema references are supported.');
  assertLocalRefs(item);
 }
}
const sha=data=>createHash('sha256').update(data).digest('hex');
export async function generate(donor,out){
 const head=execFileSync('git',['-C',donor,'rev-parse','HEAD'],{encoding:'utf8'}).trim();if(head!==PIN)throw Error('quicktype source pin mismatch');
 execFileSync('git',['-C',donor,'diff','--exit-code','--','packages/quicktype-core/src','package-lock.json'],{stdio:'pipe'});
 await fs.mkdir(out,{recursive:false});
 const require=createRequire(path.join(donor,'package.json'));
 const Q=require(path.join(donor,'packages/quicktype-core/dist/index.js'));
 const Ajv=require('ajv'),addFormats=require('ajv-formats'),ajv=new Ajv({allErrors:true,strict:false});addFormats(ajv);
 const L=createRequire(import.meta.url)(path.join(ROOT,'static_workbench/web/living-lexicon.js'));
 const current={schema:'static.human-terminal-receipt/v1',status:'complete',engine:'fixture',request:'Verify my backup',completedAt:'2026-12-20T12:00:00Z',scope:'files',exclude:[],manifest:[{path:'a.epub',size:1,sha256:'a'.repeat(64)}]};
 const worksheet=L.collectionWorksheet(current,current);
 const receipt={schema:'static.codegen-schema-receipt/v1',source:{repository:'glideapps/quicktype',commit:PIN,engine:require('quicktype-core/package.json').version},node:process.version,schemas:[],equivalenceClaim:'STRUCTURAL_MODELS_ONLY_NOT_FULL_RUNTIME_VALIDATION'};
 for(const [id,name,fixture] of [['receipt','HumanTerminalReceipt',current],['worksheet','CollectionWorksheet',worksheet]]){
  const raw=await fs.readFile(path.join(ROOT,'codegen/schemas',id+'.schema.json'),'utf8'),schema=JSON.parse(raw);assertLocalRefs(schema);
  const validate=ajv.compile(schema);if(!validate(fixture))throw Error(JSON.stringify(validate.errors));
  const bad=structuredClone(fixture);if(id==='receipt')bad.manifest[0].sha256='bad';else bad.independentlyVerified=true;
  if(validate(bad))throw Error('Invalid schema fixture accepted');
  await fs.writeFile(path.join(out,id+'.fixture.json'),JSON.stringify(fixture,null,2)+'\n');
  const records=[];
  for(const lang of ['typescript','rust']){
   const input=new Q.JSONSchemaInput(undefined);await input.addSource({name,schema:raw});
   const data=new Q.InputData();data.addInput(input);
   const options={inputData:data,lang,rendererOptions:lang==='typescript'?{'just-types':'true'}:{}};
   const first=(await Q.quicktype(options)).lines.join('\n')+'\n';
   const input2=new Q.JSONSchemaInput(undefined);await input2.addSource({name,schema:raw});const data2=new Q.InputData();data2.addInput(input2);
   const second=(await Q.quicktype({...options,inputData:data2})).lines.join('\n')+'\n';
   if(first!==second)throw Error('Generation was not repeatable');
   const file=id+(lang==='rust'?'.rs':'.ts');await fs.writeFile(path.join(out,file),first);
   records.push({language:lang,file,sha256:sha(first),repeatedIdentically:true});
  }
  receipt.schemas.push({id,schemaSha256:sha(raw),validFixture:true,invalidFixtureRejected:true,outputs:records});
 }
 await fs.writeFile(path.join(out,'generation.receipt.json'),JSON.stringify(receipt,null,2)+'\n');
}
if(process.argv[1]===fileURLToPath(import.meta.url)){
 const [donor,out]=process.argv.slice(2);if(!donor||!out)throw Error('Usage: node codegen/schema-generate.mjs QUICKTYPE_ROOT NEW_OUTPUT_DIR');
 await generate(path.resolve(donor),path.resolve(out));
}
