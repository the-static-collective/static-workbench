"""Exercise the standalone lab using synthetic selections only."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import circulation
import compost as c
import seed_factory as factory

HERE=Path(__file__).resolve().parent


class SeedFactory(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.db=c.connect(self.root/'private')
        self.addCleanup(self.db.close)
        c.ingest(self.db,HERE/'jukebox.json',lambda _:None)

    def make(self,occ=1,**params):
        return factory.build(self.db,self.root,occ,**params)

    def run_lab(self,folder,*args,code=0):
        p=subprocess.run([sys.executable,'-I','-B','lab.py',*args],cwd=folder/'project',
                         capture_output=True,timeout=15)
        self.assertEqual(p.returncode,code,(p.stdout,p.stderr))
        return json.loads(p.stdout)

    def test_preview_and_build(self):
        before=self.db.total_changes
        preview=self.make(preview=True)
        self.assertFalse((self.root/'seeds').exists())
        one=self.make(expected=preview['id'])
        two=self.make()
        self.assertEqual(one['id'],two['id'])
        self.assertNotEqual(one['directory'],two['directory'])
        self.assertEqual(one['adapter'],'jukebox')
        self.assertEqual(one['tests'],6)
        self.assertEqual(self.db.total_changes,before)
        self.assertEqual(len(one['sources']),6)
        for source in one['sources']:
            target=circulation.resolve(self.db,source['ref'])
            expected=self.db.execute('SELECT body FROM card WHERE id=?',(target['id'],)).fetchone()[0]
            self.assertEqual((Path(one['directory'])/'project'/source['path']).read_bytes(),expected.encode())

    def test_stale_preview_and_secret(self):
        previous=self.make(preview=True)
        self.db.execute('UPDATE card SET flag=1 WHERE id=3')
        with self.assertRaisesRegex(ValueError,'changed'):
            self.make(expected=previous['id'])
        self.db.execute('UPDATE card SET flag=1 WHERE id=1')
        with self.assertRaises(ValueError):
            self.make()
        self.assertFalse((self.root/'seeds').exists())

    def test_check_and_return(self):
        folder=Path(self.make()['directory'])
        results=self.run_lab(folder,'test')
        self.assertEqual([r['status'] for r in results],['pass']*6)
        self.assertEqual(results[-1]['test'],'integration')
        returned=self.run_lab(folder,'test','--return-note')
        self.assertTrue(circulation.record(self.db,returned)['created'])
        self.assertFalse(circulation.record(self.db,returned)['created'])
        self.assertFalse(circulation.returns(self.db,1)[0]['evidence'])
        self.assertFalse(any(self.run_lab(folder,'verify').values()))

    def test_manifest_checks_edits(self):
        folder=Path(self.make()['directory'])
        baseline=json.loads((folder/'human-terminal-receipt.json').read_text())
        self.assertEqual(baseline['schema'],'static.human-terminal-receipt/v1')
        self.assertEqual(baseline['manifest'],self.run_lab(folder,'snapshot')['manifest'])
        project=folder/'project'
        (project/'extra.txt').write_text('x')
        (project/'implementation.py').write_text('def exercise(need, sample): return False')
        (project/'README.md').unlink()
        diff=self.run_lab(folder,'verify',code=1)
        self.assertEqual(diff,dict(added=['extra.txt'],missing=['README.md'],changed=['implementation.py']))
        self.assertTrue(all(x['status']=='fail' for x in self.run_lab(folder,'test',code=1)))

    def test_pending_adapter_and_gaps(self):
        folder=Path(self.make(needs=['retrieval','new feature'])['directory'])
        self.assertTrue(all(r['status']=='pending' for r in self.run_lab(folder,'test',code=2)))
        meta=json.loads((folder/'project'/'experiment.json').read_text())
        self.assertEqual(meta['parts'][1]['status'],'missing')
        self.assertIn('new feature',str(meta['questions']))
        self.assertEqual(meta['adapter'],'pending')

    def test_inert_code_and_dependency_hints(self):
        marker=self.root/'should-not-exist'
        text=f'import os\nfrom fictional.module import probe\nopen({str(marker)!r}, "w")\n# constellation'
        path=self.root/'example.json'
        path.write_text(json.dumps(dict(id='unique',current_node='r',mapping={
            'r':dict(message=dict(author=dict(role='assistant'),create_time=1799999999,
                                  content=dict(content_type='code',text=text)))})))
        c.ingest(self.db,path,lambda _:None)
        result=self.make(needs=['constellation'])
        folder=Path(result['directory'])
        self.run_lab(folder,'test',code=2)
        self.assertFalse(marker.exists())
        record=result['sources'][-1]
        self.assertEqual(record['dependencies']['imports'],['fictional','os'])
        self.assertEqual(record['dependencies']['check_manually'],['fictional'])
        self.assertTrue(record['path'].endswith('.txt'))
        self.assertNotIn(str(marker),(folder/'project'/'implementation.py').read_text())
        js=factory.dependencies("import x from 'lib'; const x=require('lib2');",'js')
        self.assertEqual(js['imports'],['lib','lib2'])
        self.assertIn('review',factory.dependencies('def )','py')['status'])

    def test_same_lead_reused_with_feedback(self):
        self.db.execute('UPDATE source SET complete=0')
        c.ingest(self.db,HERE/'crossings.json',lambda _:None)
        idea=c.search(self.db,'Fileport')[0]['occurrence']
        result=self.make(idea)
        self.assertEqual(len(result['sources']),3)
        folder=Path(result['directory'])
        plan=json.loads((folder/'project'/'experiment.json').read_text())
        self.assertEqual(plan['parts'][0]['reply'],plan['parts'][1]['reply'])
        self.assertEqual(plan['parts'][0]['signal'],'positive')
        case=json.loads((folder/'project'/'motif-case.json').read_text())
        self.assertEqual(case['reports'],[])

    def test_atomic_failure(self):
        with patch('seed_lab.inventory',side_effect=OSError('simulated')):
            with self.assertRaises(OSError):
                self.make()
        self.assertEqual(list((self.root/'seeds').iterdir()),[])

    def pack(self):
        for i in (1,2):
            c.save(self.db,i,i,note='private-curator-comment')
        return c.export(self.db,self.root/'private')['directory'],circulation.snapshot(self.db,1)['card']

    def test_pack_cli_isolation(self):
        pack,card=self.pack()
        root=self.root/'output'
        cmd=[sys.executable,str(HERE/'compost.py'),'--store',str(root),'seed',card,'--pack',pack]
        result=json.loads(subprocess.check_output(cmd))
        self.assertFalse((root/'compost.sqlite3').exists())
        self.assertEqual(len(result['sources']),2)
        self.assertEqual(result['adapter'],'pending')
        for path in (Path(result['directory'])/'project').rglob('*'):
            if path.is_file():
                self.assertNotIn(b'private-curator-comment',path.read_bytes())
                self.assertNotIn(b'def dedupe',path.read_bytes())
        with self.assertRaises(ValueError):
            factory.build_pack(pack,root,circulation.snapshot(self.db,4)['card'])
        (Path(pack)/'cards.jsonl').write_text('')
        with self.assertRaises(ValueError):
            factory.build_pack(pack,root,card)

    @unittest.skipUnless(shutil.which('node'),'Node unavailable')
    def test_node_pack_adapter(self):
        pack,card=self.pack()
        root=self.root/'out'
        code="""const {seed}=require('./static-client.cjs');
        (async()=>{const args=process.argv.slice(1), p=await seed(...args);
        if(p.directory)throw Error('preview wrote a file');
        console.log(JSON.stringify(await seed(...args,{expected:p.id})));})();"""
        result=json.loads(subprocess.check_output(['node','-e',code,pack,card,str(root)],cwd=HERE))
        self.assertEqual(len(result['sources']),2)
        self.assertFalse((root/'compost.sqlite3').exists())
        self.assertTrue(Path(result['directory']).is_dir())

    @unittest.skipUnless(os.environ.get('COMPOST_TEST_MOTIF')=='1','Optional MOTIF')
    def test_native_motif(self):
        result=self.make(native=True)
        folder=Path(result['directory'])/'project'
        case=json.loads((folder/'motif-case.json').read_text())
        reasoning=json.loads((folder/'motif-plan.json').read_text())
        self.assertEqual(reasoning['schema'],'motif.reason-spine/v1')
        self.assertEqual(reasoning['external_action'],'NONE')
        self.assertIn(reasoning['next_probe']['id'],[r['id'] for r in case['tests']])
        self.assertEqual(reasoning['reported_source_claims'],0)

    @unittest.skipUnless(shutil.which('node') and os.environ.get('COMPOST_LEXICON'),'Optional Human Terminal')
    def test_human_terminal_receipts(self):
        lexicon=Path(os.environ['COMPOST_LEXICON']).resolve()
        import hashlib
        self.assertEqual(hashlib.sha256(lexicon.read_bytes()).hexdigest(),
                         '89b71dbb51a3e5aa1b83463fecc76f87451089d2b9874737f10b9e7f2def26c1')
        folder=Path(self.make()['directory'])
        baseline=folder/'human-terminal-receipt.json'
        (folder/'project'/'implementation.py').write_text('# revised adapter')
        current=folder/'current.json'
        current.write_text(json.dumps(self.run_lab(folder,'snapshot')))
        code="""const fs=require('node:fs'),client=require('./static-client.cjs');
        const [lib,a,b]=process.argv.slice(1),read=x=>fs.readFileSync(x,'utf8');
        console.log(JSON.stringify(client.compareSeed(require(lib),read(a),read(b))));"""
        result=json.loads(subprocess.check_output(['node','-e',code,str(lexicon),str(baseline),str(current)],cwd=HERE))
        self.assertEqual(result['facts']['category'],'changed')
        self.assertEqual(result['facts']['focus'],'implementation.py')
        self.assertEqual(result['case']['reports'],[])
