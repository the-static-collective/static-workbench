"""All archaeology examples use local synthetic sources."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import archaeology as a
import circulation
import compost as c
import intake

HERE=Path(__file__).resolve().parent


class Archaeology(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=c.connect(self.root/'store')
        self.addCleanup(self.db.close)

    def orchard(self):
        intake.register(self.db,'catalog',HERE/'sample-songs.json')
        c.ingest(self.db,HERE/'orchard.json',lambda _:None)
        return c.search(self.db,'chime',tag='code')[0]['occurrence']

    def steps(self,occ,**options):
        return a.trace(self.db,occ,**options)['entries']

    def test_path_and_evidence(self):
        occ=self.orchard()
        old=self.db.total_changes
        entries=self.steps(occ)
        self.assertEqual(self.db.total_changes,old)
        self.assertEqual(entries,self.steps(occ))
        self.assertEqual([e['date'] for e in entries],sorted(e['date'] for e in entries))
        steps=sorted(entries,key=lambda e:e['step'])
        self.assertEqual([e['medium'] for e in steps],['Code block','Conversation','Conversation','Song','Song'])
        self.assertEqual([e['via']['relation'] for e in steps[1:]],
                         ['same message','parent message','shared phrase','catalog child'])
        self.assertEqual(steps[3]['via']['clues'],['the bell in the orchard is full of bees'])
        self.assertEqual(steps[4]['via']['step'],4)
        self.assertIn('snow',steps[4]['via']['only_here'])
        self.assertTrue(steps[4]['possible'])
        self.assertEqual(steps[4]['via']['evidence'],'recorded')
        for e in entries:
            self.assertEqual(circulation.snapshot(self.db,e['occurrence']),e['ref'])
        self.assertEqual(len(self.steps(occ,mode='recorded')),3)
        self.assertEqual(len(self.steps(1,mode='recorded')),2)

    def test_limits(self):
        occ=self.orchard()
        self.assertEqual(len(self.steps(occ,limit=1)),1)
        self.assertEqual(len(self.steps(occ,depth=1)),2)
        for extra in [dict(depth=0),dict(depth=6),dict(limit=25),dict(mode='arbitrary'),dict(limit=True)]:
            with self.assertRaises(ValueError):
                self.steps(occ,**extra)
        with self.assertRaises(ValueError):
            self.steps(-1)

    def test_no_sibling_or_date_invention(self):
        c.ingest(self.db,HERE/'demo.json',lambda _:None)
        alt=c.search(self.db,'release year')[0]
        rows=self.steps(alt['occurrence'],mode='recorded')
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['role'],'user')
        self.assertEqual(rows[1]['branch'],'alternate')
        self.assertIsNone(rows[1]['date'])
        self.assertIsNone(rows[1]['date_basis'])
        self.assertNotIn('That worked',json.dumps(rows))

    def test_incomplete_and_flagged_sources(self):
        occ=self.orchard()
        self.db.execute('UPDATE source SET complete=0 WHERE type="catalog"')
        self.assertEqual(len(self.steps(occ)),3)
        self.db.execute('UPDATE card SET flag=1 WHERE id=(SELECT card FROM hit WHERE rowid=?)',(occ,))
        with self.assertRaises(ValueError):
            self.steps(occ)
        self.assertNotIn(occ,[e['occurrence'] for e in self.steps(3)])

    def test_revisions_through_absence(self):
        docs=self.root/'docs'
        docs.mkdir()
        p=docs/'phrase.md'
        p.write_text('The first clock')
        intake.register(self.db,'documents',docs)
        p.unlink()
        intake.refresh(self.db)
        p.write_text('A second calendar')
        intake.refresh(self.db)
        for occ,edge in [(1,'later scan'),(2,'earlier scan')]:
            hits=self.steps(occ,mode='recorded')
            self.assertEqual(len(hits),2)
            self.assertEqual(next(r['via'] for r in hits if r['via'])['relation'],edge)
            self.assertTrue(all(r['date_basis']=='file modified' for r in hits))

    def test_catalog_cycle_and_id_isolation(self):
        catalog=self.root/'songs.json'
        rows=[dict(id='alpha',title='A lighthouse over the waterfall',parent_id='beta'),
              dict(id='beta',title='B',parent_id='alpha'),
              dict(id='gamma',title='A lighthouse over the waterfall')]
        catalog.write_text(json.dumps(rows))
        intake.register(self.db,'catalog',catalog)
        self.assertEqual(len(self.steps(1)),2)
        self.assertEqual(len(self.steps(3)),1)

    def test_repeats_and_order(self):
        path=self.root/'notes.jsonl'
        path.write_text(''.join(json.dumps(dict(id=str(i),text='Imagine the orchard sings at midnight',
                       time=1700000000+i))+'\n' for i in range(22)))
        c.ingest(self.db,path,lambda _:None)
        rows=self.steps(1)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[1]['via']['relation'],'identical card')
        self.assertTrue(rows[1]['possible'])
        self.assertEqual(len(self.steps(1,mode='recorded')),1)

    def pack(self):
        occ=self.orchard()
        for n in [1,3]:
            row=self.db.execute('SELECT card FROM hit WHERE rowid=?',(n,)).fetchone()
            c.save(self.db,row[0],n,note='unrelated private note')
        folder=Path(c.export(self.db,self.root/'store')['directory'])
        return folder,circulation.snapshot(self.db,3)['card'],circulation.snapshot(self.db,occ)['card']

    def test_pack_scope_cli(self):
        folder,seed,omitted=self.pack()
        answer=a.trace_pack(folder,seed)
        self.assertEqual(answer['scope'],'pack')
        self.assertEqual(len(answer['entries']),2)
        self.assertNotIn('chime',json.dumps(answer))
        self.assertNotIn('unrelated private note',json.dumps(answer))
        self.assertNotIn('The clock that kept bees',json.dumps(answer))
        self.assertTrue(all('occurrence' not in e and 'id' not in e for e in answer['entries']))
        with self.assertRaises(ValueError):
            a.trace_pack(folder,omitted)
        unused=self.root/'unused'
        cli=[sys.executable,str(HERE/'compost.py'),'--store',str(unused),'archaeology',seed,'--pack',str(folder)]
        self.assertEqual(json.loads(subprocess.check_output(cli)),answer)
        self.assertFalse(unused.exists())
        (folder/'cards.jsonl').write_text('[]')
        with self.assertRaises(ValueError):
            a.trace_pack(folder,seed)

    @unittest.skipUnless(shutil.which('node'),'Node unavailable')
    def test_node_pack_adapter(self):
        folder,seed,_=self.pack()
        code="require('./static-client.cjs').archaeology(...process.argv.slice(1)).then(x=>console.log(JSON.stringify(x)))"
        out=subprocess.check_output(['node','-e',code,str(folder),seed],cwd=HERE)
        self.assertEqual(json.loads(out),a.trace_pack(folder,seed))

    @unittest.skipUnless(shutil.which('git'),'Git unavailable')
    def test_git_file_to_commit_and_parent(self):
        repo=self.root/'repo'
        repo.mkdir()
        def git(*args):
            subprocess.check_call(['git','-c','user.name=Test','-c','user.email=test@example.invalid',
                                   '-c','commit.gpgsign=false',*args],cwd=repo)
        git('init','-q','-b','main')
        git('commit','--allow-empty','-qm','Clock idea')
        (repo/'clock.py').write_text('def chime(): return 12')
        git('add','clock.py')
        git('commit','-qm','Implement bell')
        intake.register(self.db,'git',repo)
        occ=c.search(self.db,'chime')[0]['occurrence']
        entries=self.steps(occ,mode='recorded')
        self.assertEqual([e['medium'] for e in entries],['Git commit','Git commit','Git file'])
        self.assertEqual({e['via']['relation'] for e in entries if e['via']},
                         {'observed at commit','parent commit'})
        self.assertIsNone(entries[-1]['date'])
