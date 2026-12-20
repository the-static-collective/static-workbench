#!/usr/bin/env bun
// Only committed five-case fixtures are executed. No arbitrary-source endpoint.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {assertFixtureAst} from './fixture-policy.mjs';
const PIN='edc189201954ff29416ea760f701cc42ba70a221';
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const [donorArg,outArg]=process.argv.slice(2);if(!donorArg||!outArg)throw Error('Supply original compiler checkout and new output directory');
const donor=path.resolve(donorArg),out=path.resolve(outArg);
async function command(argv:string[],cwd=ROOT){
 const p=Bun.spawn(argv,{cwd,stdout:'pipe',stderr:'pipe'});
 const [stdout,stderr,exitCode]=await Promise.all([new Response(p.stdout).text(),new Response(p.stderr).text(),p.exited]);
 return {stdout,stderr,exitCode};
}
const head=await command(['git','rev-parse','HEAD'],donor);if(head.stdout.trim()!==PIN)throw Error('Compiler source pin mismatch');
if((await command(['git','diff','--exit-code','--','packages/compiler/src','packages/compiler/index.ts','bun.lock'],donor)).exitCode)throw Error('Compiler source differs from source pin');
await fs.mkdir(out,{recursive:false});
const require=createRequire(path.join(donor,'packages/compiler/package.json'));
const {parseSync}=require('oxc-parser');
function validateFixture(source:string){
 const parsed=parseSync('/fixture.ts',source);if(parsed.errors.length)throw Error('Fixture syntax rejected');
 assertFixtureAst(parsed.program);
}
const {compileEntry}=await import(pathToFileURL(path.join(donor,'packages/compiler/src/compile-entry.ts')).href);
const {harness,formatRust}=await import(pathToFileURL(path.join(donor,'packages/compiler/src/harness/index.ts')).href);
const sha=(x:string)=>createHash('sha256').update(x).digest('hex');
const fixtures=JSON.parse(await fs.readFile(path.join(ROOT,'codegen/fixtures/translation.json'),'utf8'));
const records:any[]=[],programs:any[]=[];
for(const f of fixtures){
 validateFixture(f.source);
 const key=path.join(out,f.id+'.ts');await fs.writeFile(key,f.source);
 const read=(k:string)=>k===key?f.source:null;
 const first=compileEntry(key,read),second=compileEntry(key,read);
 if(JSON.stringify(first)!==JSON.stringify(second))throw Error('Translation not repeatable');
 if(first.files.length!==1||first.warnings.length)throw Error('Fixture emitted multiple files or warnings: '+JSON.stringify(first.warnings));
 const rust=await formatRust(first.files[0].content);await fs.writeFile(path.join(out,f.id+'.rs'),rust);
 const source=await command([process.execPath,key]);
 records.push({id:f.id,sourceSha256:sha(f.source),rustSha256:sha(rust),source,expected:f.expected,repeatedIdentically:true,limitations:'DECLARED_FIXTURE_ONLY'});
 programs.push({id:'human_terminal_'+f.id,src:rust});
}
const native=await harness.runBatch(programs);
for(const record of records){
 const rust=native.get('human_terminal_'+record.id);
 record.rust={ok:rust?.ok,exitCode:rust?.exitCode,stdout:rust?.stdout,errors:rust?.errors,stderr:rust?.stderr};
 record.match=record.source.exitCode===0&&rust?.ok&&record.source.stdout===rust.stdout&&rust.stdout===record.expected;
}
const rejected=[];
for(const source of ['eval("1+1");','Object.setPrototypeOf({}, {});']){
 let compilerRefused=false;try{compileEntry('/unsupported.ts',()=>source);}catch{compilerRefused=true;}
 let refused=false;try{validateFixture(source);}catch{refused=true;}
 rejected.push({source,refused,stage:'ADAPTER_SUBSET_POLICY',upstreamLoweringRefused:compilerRefused,executed:false});
}
const receipt={schema:'static.codegen-translation-receipt/v1',source:{repository:'HoodieCollin/typescript-to-rust',commit:PIN},versions:{bun:Bun.version,rustc:(await command(['rustc','--version'])).stdout.trim(),cargo:(await command(['cargo','--version'])).stdout.trim(),rustfmt:(await command(['rustfmt','--version'])).stdout.trim()},cases:records,rejected,passed:records.every(r=>r.match)&&rejected.every(r=>r.refused),claim:'FINITE_FIXTURE_MATCH_NOT_LANGUAGE_WIDE_EQUIVALENCE'};
await fs.writeFile(path.join(out,'translation.receipt.json'),JSON.stringify(receipt,null,2)+'\n');
console.log(JSON.stringify(receipt));
if(!receipt.passed)throw Error('Translation fixture divergence; inspect receipt');
