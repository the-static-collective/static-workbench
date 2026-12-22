import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {join} from 'node:path';
const sha=x=>createHash('sha256').update(x).digest('hex');
const [input,out]=process.argv.slice(2);
assert.ok(input&&out,'usage: node scripts/capillary-006.mjs REVIEW NEW_DIRECTORY');
const review=JSON.parse(readFileSync(input,'utf8'));
const {content_sha256,...body}=review;
assert.equal(sha(JSON.stringify(body)),content_sha256);
assert.equal(review.schema,'cannon.graft-new-operator-review.v0');
assert.equal(review.status,'HOLD_GENERATED_OPERATOR_UNADMITTED');
assert.equal(review.source_owner.commit,'5023b594b0daa4f0328d01643a7f258b71f60bb9');
assert.equal(review.original_original_motif_commit,'5ee9207f04af2826750863526af7f92b31ef8578');
assert.equal(review.independent_final.correct,6);
assert.equal(review.independent_final.n,6);
assert.equal(review.operator_admitted,false);
assert.equal(review.generated.installed,false);
assert.equal(review.generated.executable_permissions,'NONE');
assert.equal(review.automatic_repo_writes,0);
assert.equal(review.external_requests,0);
assert.equal(review.generated.head_relation,'inspected');
assert.deepEqual(review.generated.required_guards,['broken','permits']);
assert.equal(sha(review.generated.source),review.generated.source_sha256);
const descriptor={schema:'static.teachme/v1',repository:'the-static-collective/static-workbench',
 purpose:'Held synthetic capability candidate; discovery only, not adoption.',useme:'USEME.md',
 capabilities:[{id:'inspected',summary:'Propose a synthetic inspected predicate under both graph guards; no physical action.',
 inputs:['synthetic-world','roles'],outputs:['proposed-synthetic-add-or-refusal'],effects:[],
 source:'generated/inspected.mjs',state:'candidate'}],neighbors:[]};
mkdirSync(out);
mkdirSync(join(out,'generated'));
writeFileSync(join(out,'generated/inspected.mjs'),review.generated.source,{flag:'wx'});
writeFileSync(join(out,'TEACHME.json'),JSON.stringify(descriptor,null,2)+'\n',{flag:'wx'});
writeFileSync(join(out,'USEME.md'),'# Held candidate\nDiscovery only. Review receipt is unsigned; no execution or adoption authority.\n',{flag:'wx'});
writeFileSync(join(out,'review.json'),JSON.stringify(review,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({schema:'capillary.recirculation/1',review_sha256:content_sha256,source_sha256:review.generated.source_sha256,descriptor,authority:'NONE',receipt_authentication:'NOT_ESTABLISHED'}));
