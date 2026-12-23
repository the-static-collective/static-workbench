import {test} from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {copyFileSync, mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {fileURLToPath} from 'node:url';

const donor = process.env.COMPOST_IDEA_GROVE_LIB;
const here = fileURLToPath(new URL('.', import.meta.url));
const sha = '0'.repeat(64);

test('original Playtable and Composer render one bounded brief reproducibly', {skip: !donor}, t => {
  const dir = mkdtempSync(join(tmpdir(), 'grove-'));
  t.after(() => rmSync(dir, {recursive: true, force: true}));
  const brief = join(dir, 'brief.json');
  const excerpt = 'A pocket jukebox should resume offline.';
  const original = {schema: 'static.grove-brief/1', id:sha, ref:{card:sha, locator:sha},
                    excerpt, truncated:false};
  writeFileSync(brief, JSON.stringify(original));
  const args = ['grove-composer.mjs', brief, donor, '2026-12-22T00:00:00Z'];
  const run = () => execFileSync(process.execPath, args, {cwd: here, encoding:'utf8'});
  const out = run();
  assert.equal(out, run());
  const result = JSON.parse(out);
  assert.equal(result.hand.schema, 'paula.playtable-hand/v1');
  assert.equal(result.hand.cards[0].text, excerpt);
  assert.equal(result.hand.adjacencies.length, 3);
  for (const e of result.hand.adjacencies) assert.equal(e.authority, 'none');
  assert.match(result.instrumentPrompt, /Failure condition/);
  assert.ok(result.instrumentPrompt.includes(excerpt));

  copyFileSync(join(donor,'composer.ts'),join(dir,'composer.ts'));
  writeFileSync(join(dir,'playtable.ts'), readFileSync(join(donor,'playtable.ts'),'utf8')+'\n');
  const blocked = spawnSync(process.execPath, ['grove-composer.mjs', brief, dir,
    '2026-12-22T00:00:00Z'], {cwd:here, encoding:'utf8'});
  assert.notEqual(blocked.status, 0);
  assert.match(blocked.stderr, /pinned/);
  assert.equal(blocked.stdout, '');

  writeFileSync(brief, JSON.stringify({...original, privateHistory:'Unselected text'}));
  const oversizedScope = spawnSync(process.execPath, args, {cwd:here, encoding:'utf8'});
  assert.notEqual(oversizedScope.status, 0);
  assert.equal(oversizedScope.stdout, '');
});
