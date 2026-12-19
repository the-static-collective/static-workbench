#!/usr/bin/env node
'use strict';
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const lexicon=require('../static_workbench/web/living-lexicon.js');

function readExamples(markdown) {
 const marker=/^```human-terminal[ \t]*\r?\n([\s\S]*?)^```[ \t]*\r?$/gm;
 const examples=[],seen=new Set();
 for(const match of markdown.matchAll(marker)){
  if(match[1].length>4096)throw Error("Example exceeds 4096 characters");
  const example=JSON.parse(match[1]);
  if(!example||typeof example!=="object"||Object.keys(example).some(k=>!["id","intent","expect"].includes(k))||!/^[a-z][a-z0-9-]{0,63}$/.test(example.id)||typeof example.intent!=="string"||!example.intent.trim()||example.intent.length>500||!example.expect||typeof example.expect!=="object"||Array.isArray(example.expect)||!["planned","help","clarify"].includes(example.expect.status)||!Array.isArray(example.expect.steps)||example.expect.steps.some(s=>typeof s!=="string")||Object.keys(example.expect).some(k=>!["status","steps","scope","needs"].includes(k)))throw Error("Invalid Human Terminal example");
  if(seen.has(example.id))throw Error("Duplicate example: "+example.id);
  seen.add(example.id);examples.push(example);
 }
 if(!examples.length||examples.length>100)throw Error("Expected 1–100 Human Terminal examples");
 return examples;
}

function checkExamples(examples,lexicon){
 const tags=new Set(lexicon.commands.map(c=>c.tag));
 return examples.map(example=>{
  if(example.expect.steps.some(tag=>!tags.has(tag)))throw Error("Unknown expected command in "+example.id);
  const actual=lexicon.infer(example.intent);
  const differences=Object.entries(example.expect).filter(([k,v])=>JSON.stringify(actual[k])!==JSON.stringify(v)).map(([k,v])=>({field:k,expected:v,actual:actual[k]}));
  return {id:example.id,intent:example.intent,pass:differences.length===0,differences,plan:actual};
 });
}

async function demo(example){
 const plan=lexicon.infer(example.intent);
 if(plan.status!=='planned')throw Error('This example is explanation or clarification only.');
 const fixture=(name,body)=>({name,size:Buffer.byteLength(body),body});
 const primary=[fixture('a.pdf','same'),fixture('b.pdf','same'),fixture('notes.txt','new')];
 const reference=[fixture('a.pdf','same'),fixture('notes.txt','old'),fixture('missing.pdf','other')];
 const digest=async file=>createHash('sha256').update(file.body).digest('hex');
 return {example:example.id,source:'synthetic in-memory fixtures only',plan,result:await lexicon.execute(plan,primary,reference,plan.scope,digest)};
}

async function main(argv){
 const examples=readExamples(readFileSync(join(__dirname,'..','README.md'),'utf8'));
 const [action='help',id,...extra]=argv;
 if(extra.length||(!['help','plan','demo','check'].includes(action))||(['plan','demo'].includes(action)?!id:!!id))throw Error('Usage: node scripts/readme-run.cjs [help | plan ID | demo ID | check]');
 let value;
 if(action==='help')value={commands:lexicon.commands,examples:examples.map(({id,intent})=>({id,intent}))};
 else if(action==='plan'||action==='demo'){
  const example=examples.find(e=>e.id===id);
  if(!example)throw Error('Unknown example: '+id);
  value=action==='demo'?await demo(example):lexicon.infer(example.intent);
 }else{
  const results=checkExamples(examples,lexicon);
  value={passed:results.filter(r=>r.pass).length,total:results.length,results};
  if(value.passed!==value.total)process.exitCode=1;
 }
 console.log(JSON.stringify(value,null,2));
}
if(require.main===module)main(process.argv.slice(2)).catch(err=>{console.error(err.message);process.exitCode=2;});
module.exports={readExamples,checkExamples};
