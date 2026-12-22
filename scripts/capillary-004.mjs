import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const source = readFileSync(new URL('../vendor/graft029/missing-operator-forge-029.mjs', import.meta.url));
const blob = createHash('sha1').update('blob '+source.length+'\0').update(source).digest('hex');
assert.equal(blob,'3ce0366a26b927a63cf22f0e99a70e4f3db89258','GRAFT source pin mismatch');
const {cultivate,digest,casesForSyntheticGraph} = await import('data:text/javascript;base64,'+source.toString('base64'));
const body={schema:'motif.missing-operator.v0',scope:'CLOSED_SYNTHETIC_REWRITE_ONLY',
 status:'PROVEN_UNREACHABLE_UNDER_ORIGINAL_FIXED_VERBS',
 original_source_commit:'5ee9207f04af2826750863526af7f92b31ef8578',
 requested_goal:['inspected','bike1'],requested_target_type:'bike',
 proof:{invariant:'NO_ORIGINAL_VERB_ADDS_REQUESTED_PREDICATE',exact_predicate_absent_from_start:true,all_original_effects_exclude_predicate:true},
 permission_to_propose_local_code:true,permission_to_deploy:false,permission_to_contact:false};
const gap={...body,content_sha256:digest(body)};
const cases=casesForSyntheticGraph();
const result=await cultivate(gap,cases);
assert.deepEqual(result,await cultivate(gap,cases));
assert.equal(result.status,'HELD_GENERATED_OPERATOR_FAMILY');
assert.deepEqual(result.selected.guard_contract,['broken','permits']);
assert.equal(result.leaderboard.filter(x=>x.held_validated).length,1);
assert.ok(result.leaderboard.filter(x=>!x.held_validated).every(x=>x.failures.length));
const negative=structuredClone(cases);negative.selection[0].expect=false;
const refusal=await cultivate(gap,negative);
assert.equal(refusal.status,'HOLD_AMBIGUOUS_OR_UNSOLVED');
assert.equal(refusal.selected,null);
await assert.rejects(()=>cultivate({...gap,permission_to_deploy:true},cases));
console.log(JSON.stringify({schema:'capillary.native-replay/1',source_commit:'5023b594b0daa4f0328d01643a7f258b71f60bb9',source_blob:blob,gap_origin:'synthetic_owner_test_fixture_not_independent_MOTIF_proof',node:process.version,gap,cases,result,refusal,adoption:'NONE'},null,2));
