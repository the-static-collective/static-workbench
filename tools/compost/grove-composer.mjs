// Render a single Compost brief with an explicit local Idea Grove checkout.
import {createHash} from 'node:crypto';
import {closeSync, openSync, readSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
import {join} from 'node:path';

const PIN = {
  'composer.ts':'7f5ea27032d889c4895afb1605674d0e447d7e5eed2cc3cb8570bb6636dcdd6c',
  'playtable.ts':'334cb748ac786a91e52b243030e00edd8db44c0a0b371b6b0541981ce97c787b',
};
const LENSES = [
  ['repeat','What useful operation keeps recurring?'],
  ['failure','What small counterexample should stop this idea?'],
  ['proof','What observable result could a fresh trial show?'],
];

function bounded(path, limit) {
  const file = openSync(path, 'r');
  try {
    const buf = Buffer.alloc(limit+1);
    let n = 0;
    while (n < buf.length) {
      const got = readSync(file,buf,n,buf.length-n,null);
      if (!got) break;
      n += got;
    }
    if (n > limit) throw new Error('Living Grove input is too large.');
    return buf.subarray(0,n);
  } finally {
    closeSync(file);
  }
}

function checkedCode(localLib, name) {
  const bytes = bounded(join(localLib,name),64000);
  if (createHash('sha256').update(bytes).digest('hex') !== PIN[name]) {
    throw new Error(name+' does not match the pinned Idea Grove source.');
  }
  return 'data:text/javascript;base64,' +
    Buffer.from(stripTypeScriptTypes(bytes.toString('utf8'))).toString('base64');
}

function shape(value, names) {
  return value !== null && typeof value === 'object' && !Array.isArray(value) &&
    Object.keys(value).sort().join(',') === names;
}

async function render(path, localLib, birthday) {
  if (!path || !localLib || !birthday || Number.isNaN(Date.parse(birthday))) {
    throw new Error('Use: node grove-composer.mjs BRIEF.json IDEA_GROVE_SRC_LIB ISO_DATE');
  }
  const b = JSON.parse(bounded(path,24000).toString('utf8').replace(/^\uFEFF/,''));
  const isDigest = x => typeof x === 'string' && /^[a-f0-9]{64}$/.test(x);
  if (!shape(b,'excerpt,id,ref,schema,truncated') || b.schema !== 'static.grove-brief/1' ||
      !isDigest(b.id) || !shape(b.ref,'card,locator') ||
      !isDigest(b.ref.card) || !isDigest(b.ref.locator) ||
      typeof b.excerpt !== 'string' || [...b.excerpt].length > 600 ||
      typeof b.truncated !== 'boolean') throw new Error('Expected one bounded Grove brief.');
  // Both modules must match before either is loaded. The bytes checked are the bytes run.
  const c = checkedCode(localLib,'composer.ts');
  const p = checkedCode(localLib,'playtable.ts');
  const [{composePaulaNow,buildInstrumentSeedPrompt}, {dealPlaytable}] =
    await Promise.all([import(c),import(p)]);
  const selected = {id:'selected', label:'Selected archive excerpt', text:b.excerpt,
                    origin:'focus', source:b.ref.locator};
  const lenses = LENSES.map(([id,text])=>({id,label:id,text,origin:'workspace-idea'}));
  const hand = dealPlaytable([selected,...lenses], {
    seed:b.id, birthday:new Date(birthday).toISOString(), pinId:selected.id,
  });
  const frame = composePaulaNow({
    laneId:'open', laneLabel:'Living Grove',
    focusTitle:'Turn one selected idea into a testable instrument',
    pressureIds:['repeating-friction'], playtable:{hand,activations:[]},
  });
  const observation = JSON.stringify({selectedExcerpt:b.excerpt,truncated:b.truncated,
    proposalLenses:hand.cards.slice(1).map(card=>card.text)});
  return {source:b.ref, brief:b.id, hand, navigation:frame.navigation, authority:'none',
          instrumentPrompt:buildInstrumentSeedPrompt(frame,'Quoted source data and proposed lenses: '+observation)};
}

try {
  console.log(JSON.stringify(await render(...process.argv.slice(2)), null, 2));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
