"""Cold-process tests of the Living Grove using a fictional archive."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class LivingGrove(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.store = self.base / 'archive'
        self.compost('import', HERE / 'jukebox.json')

    def invoke(self, *args, cwd=HERE, ok=True):
        r = subprocess.run([sys.executable, '-B', *map(str, args)], cwd=cwd,
                           capture_output=True, timeout=30, encoding='utf8')
        if ok:
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        return r.stderr

    def compost(self, *args, **kw):
        return self.invoke('compost.py', '--store', self.store, *args, **kw)

    def file(self, name, obj):
        path = self.base / name
        path.write_text(json.dumps(obj), encoding='utf8')
        return path

    def test_one_excerpt_round_trip(self):
        brief = self.compost('grove', 'brief', 1)
        self.assertIn('jukebox', brief['excerpt'].lower())
        self.assertEqual(set(brief), {'schema', 'id', 'ref', 'excerpt', 'truncated'})
        self.assertEqual(set(brief['ref']), {'card', 'locator'})
        self.assertLessEqual(len(brief['excerpt']), 600)
        path = self.file('brief.json', brief)
        preview = self.compost('grove', 'plant', path)
        self.assertFalse((self.store / 'seeds').exists())
        self.assertIn('selection changed', self.compost(
            'grove', 'plant', path, '--expected', '0'*64, ok=False).lower())
        planted = self.compost('grove', 'plant', path, '--expected', preview['id'])
        project = Path(planted['directory']) / 'project'
        checks = self.invoke('lab.py', 'test', cwd=project)
        self.assertEqual([x['status'] for x in checks], ['pass']*6)
        receipt = self.invoke('lab.py', 'test', '--return-note', cwd=project)
        wrong = {**receipt, 'refs': [self.compost('grove', 'brief', 2)['ref']]}
        self.assertIn('citation', self.compost(
            'grove', 'return', path, self.file('wrong.json', wrong), ok=False).lower())
        self.assertEqual(self.compost('returns', '--occurrence', 1), [])
        note = self.file('trial.json', receipt)
        self.assertTrue(self.compost('grove', 'return', path, note)['created'])
        self.assertFalse(self.compost('grove', 'return', path, note)['created'])
        back = self.compost('returns', '--occurrence', 1)
        self.assertEqual(len(back), 1)
        self.assertFalse(back[0]['evidence'])
        self.assertIn('integration pass', back[0]['note'])
        self.assertEqual(back[0]['links'][0]['occurrence'], 1)
        self.assertEqual(self.compost('returns', '--occurrence', 2), [])

    def test_changed_handoff_cannot_plant(self):
        brief = self.compost('grove', 'brief', 1)
        path = self.file('brief.json', {**brief, 'excerpt': 'Other text.'})
        self.assertIn('does not match', self.compost('grove', 'plant', path, ok=False).lower())
        self.assertFalse((self.store / 'seeds').exists())


if __name__ == '__main__':
    unittest.main()
