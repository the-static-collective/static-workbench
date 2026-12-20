import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {createRequire} from 'node:module';
import {assertFixtureAst} from '../scripts/fixture-policy.mjs';
import {assertLocalRefs} from '../scripts/schema-generate.mjs';
const require=createRequire(import.meta.url);
const L=require('../../static_workbench/web/living-lexicon.js');
test('generation inputs only allow local schema references',()=>{
 assert.throws(()=>assertLocalRefs({properties:{x:{$ref:'https://example.invalid/schema'}}}));
 assert.throws(()=>assertLocalRefs({items:[{$ref:'file:///private'}]}));
 assert.doesNotThrow(()=>assertLocalRefs({$ref:'#/definitions/Receipt'}));
});
test('reviewed schemas name the current runtime records and preserve trust distinctions',async()=>{
 const r=JSON.parse(await fs.readFile(new URL('../schemas/receipt.schema.json',import.meta.url),'utf8'));
 const w=JSON.parse(await fs.readFile(new URL('../schemas/worksheet.schema.json',import.meta.url),'utf8'));
 assert.equal(r.definitions.Receipt.properties.schema.const,'static.human-terminal-receipt/v1');
 assert.equal(w.properties.independentlyVerified.const,false);
 assert.equal(w.properties.goal.$ref,'#/definitions/Goal');
 assert.equal(r.definitions.ManifestRow.properties.size.maximum,Number.MAX_SAFE_INTEGER);
 const fixture={schema:'static.human-terminal-receipt/v1',status:'complete',engine:'fixture',request:'Verify backup',scope:'files',exclude:[],completedAt:'2026-12-20T12:00:00Z',manifest:[]};
 assert.equal(L.readReceipt(fixture).schema,r.definitions.Receipt.properties.schema.const);
 assert.equal(L.collectionWorksheet(fixture,fixture).schema,w.properties.schema.const);
});
test('the translation runner accepts a committed bounded fixture suite',async()=>{
 const cases=JSON.parse(await fs.readFile(new URL('../fixtures/translation.json',import.meta.url),'utf8'));
 assert.equal(cases.length,5);assert.equal(new Set(cases.map(c=>c.id)).size,5);
 for(const c of cases){assert.match(c.id,/^[a-z]+$/);assert.equal(typeof c.source,'string');assert.equal(typeof c.expected,'string');assert.ok(c.source.length<600);}
});

test('fixture policy refuses dynamic execution and prototype members before execution',()=>{
 assert.throws(()=>assertFixtureAst({type:'Program',body:[{type:'CallExpression',callee:{type:'Identifier',name:'eval'}}]}));
 assert.throws(()=>assertFixtureAst({type:'Program',body:[{type:'MemberExpression',property:{type:'Identifier',name:'setPrototypeOf'}}]}));
 assert.doesNotThrow(()=>assertFixtureAst({type:'Program',body:[{type:'CallExpression',callee:{type:'MemberExpression',computed:false,object:{type:'Identifier',name:'console'},property:{type:'Identifier',name:'log'}},arguments:[{type:'Literal',value:'carp'}]}]}));
});
