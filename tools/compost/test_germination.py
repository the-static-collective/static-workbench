"""Synthetic, offline tests of evidence and selection boundaries."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import circulation
import compost as c
import germination as g
import intake

HERE=Path(__file__).resolve().parent


class Germination(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.db=c.connect(self.root/'store')
        self.addCleanup(self.db.close)

    def load(self,name):
        c.ingest(self.db,HERE/name,lambda _:None)

    def fixture(self,rows,tip='root'):
        i=self.db.execute('SELECT count(*) FROM source').fetchone()[0]+1
        self.db.execute("INSERT INTO source(id,hash,type,complete) VALUES(?,?,'json',1)",(i,str(i)))
        t=c.index_thread(self.db,i,('origin','test',i),str(i),
                         (str(i),'Thread '+str(i),tip,rows))
        self.db.commit()
        return self.db.execute('SELECT min(rowid) FROM hit WHERE t=?',(t,)).fetchone()[0]

    def card(self,text,ts=100,role='user',kind='text'):
        return self.fixture([('root',None,role,ts,kind,text)])

    def check_status(self,occ,*needs):
        return [x['status'] for x in g.scan(self.db,occ,needs=list(needs) or None)['items'][0]['requirements']]

    def test_five_separate_sources(self):
        self.load('jukebox.json')
        before=self.db.total_changes
        result=g.scan(self.db,query='jukebox')
        self.assertEqual(result['execution'],'NONE')
        item=result['items'][0]
        self.assertEqual((item['before'],item['gained'],item['total'],item['distinct_cards']),(1,4,5,5))
        self.assertEqual(item['latest_gain'],'2025-02-01')
        self.assertIn('three items',item['next_test'])
        for row in item['requirements']:
            cite=row['lead']['source']
            self.assertEqual(cite['ref'],circulation.snapshot(self.db,cite['occurrence']))
        self.assertEqual(self.db.total_changes,before)

    def test_baseline_and_focus(self):
        self.load('jukebox.json')
        item=g.scan(self.db,since='2025-01-01')['items'][0]
        self.assertEqual((item['before'],item['gained']),(4,1))
        self.assertFalse(g.scan(self.db,since='2026-01-01')['items'])
        item=g.scan(self.db,1,needs=['local operation','subtitle alignment'])['items'][0]
        self.assertEqual(item['total'],2)
        self.assertIn('subtitle alignment',item['next_test'])

    def test_exact_phrase_and_automatic_families(self):
        idea=self.card('Could we build a tiny weather instrument?')
        self.card('def cloud_cover(): pass',200,'assistant','code')
        self.assertEqual(self.check_status(idea,'cloud cover','cloud sky'),['new','missing'])
        self.assertEqual(self.check_status(idea),[])
        self.assertEqual(g.requirements('Imagine a librarian reading neglected books.',None),[])

    def test_one_report_is_one_source(self):
        self.load('crossings.json')
        item=g.scan(self.db,1)['items'][0]
        self.assertEqual((item['gained'],item['distinct_cards']),(2,1))
        for row in item['requirements']:
            self.assertEqual(row['lead']['reply']['occurrence'],3)
            self.assertEqual(row['lead']['date'],'2025-01-11')
            self.assertEqual(row['lead']['signal'],'positive')

    def test_caution_sibling_and_conflict(self):
        idea=self.card('What if we resume?')
        self.fixture([('root',None,'assistant',150,'text','Use a checkpoint.'),
                      ('yes','root','user',160,'text','Maybe that worked?'),
                      ('bad','root','user',170,'text','That failed.')],'yes')
        self.assertEqual(self.check_status(idea),['missing'])
        self.fixture([('root',None,'assistant',180,'code','def resume(): pass'),
                      ('fail','root','user',190,'text','Still broken.')],'fail')
        self.assertEqual(self.check_status(idea),['review'])
        self.assertFalse(g.scan(self.db)['items'])

    def test_earlier_repeat_and_undated(self):
        idea=self.card('Could we transcribe recordings?')
        self.card('def transcript(): pass',None,'assistant','code')
        self.assertEqual(self.check_status(idea),['undated'])
        self.card('def transcript(): pass',100,'assistant','code')
        self.card('def transcript(): pass',150,'assistant','code')
        self.assertEqual(self.check_status(idea),['earlier'])
        self.assertFalse(g.scan(self.db)['items'])

    def test_omit_same_conversation_flagged_incomplete_and_derived(self):
        idea=self.fixture([('root',None,'user',100,'text','What if we resume?'),
                           ('code','root','assistant',200,'code','def resume(): pass')],'code')
        self.card('password = "example" # resume',210,'assistant','code')
        last=self.card('def checkpoint(): pass',230,'assistant','code')
        self.db.execute('UPDATE source SET complete=0 WHERE id=(SELECT t.s FROM thread t JOIN hit h ON t.id=h.t WHERE h.rowid=?)',(last,))
        receipt=circulation.receipt('workbench',[circulation.snapshot(self.db,idea)],'resume works')
        circulation.record(self.db,receipt)
        self.assertEqual(self.check_status(idea),['missing'])

    def test_disappeared_file(self):
        idea=self.card('What if we synchronize?')
        docs=self.root/'docs'
        docs.mkdir()
        fn=docs/'bridge.py'
        fn.write_text('def sync(): pass')
        intake.register(self.db,'documents',docs)
        self.assertEqual(self.check_status(idea),['new'])
        fn.unlink()
        intake.refresh(self.db)
        self.assertEqual(self.check_status(idea),['missing'])

    def test_validation(self):
        self.load('jukebox.json')
        for kw in (dict(needs=[]),dict(needs=['a']*9),dict(needs=[' ']),dict(since='bad'),
                   dict(limit=1000),dict(occ=False),dict(query='x'*241)):
            with self.assertRaises(ValueError):
                g.scan(self.db,**kw)
        with self.assertRaises(ValueError):
            g.scan(self.db,self.card('Could we publish?',None))

    def pack(self):
        self.load('jukebox.json')
        for i in (1,3):
            c.save(self.db,i,i,note='secretly unrelated')
        return Path(c.export(self.db,self.root/'store')['directory'])

    def test_pack_boundary_and_cli(self):
        folder=self.pack()
        data=g.scan_pack(folder)
        self.assertEqual(data['items'][0]['gained'],1)
        self.assertNotIn('secretly unrelated',json.dumps(data))
        self.assertNotIn('offline files',json.dumps(data).lower())
        self.assertNotIn('occurrence',json.dumps(data))
        self.assertNotIn('def dedupe',json.dumps(data))
        unused=self.root/'unused'
        cmd=[sys.executable,str(HERE/'compost.py'),'--store',str(unused),'germinate','--pack',str(folder)]
        self.assertEqual(json.loads(subprocess.check_output(cmd)),data)
        self.assertFalse(unused.exists())
        with self.assertRaises(ValueError):
            g.scan_pack(folder,circulation.snapshot(self.db,4)['card'])
        (folder/'cards.jsonl').write_text('')
        with self.assertRaises(ValueError):
            g.scan_pack(folder)

    @unittest.skipUnless(shutil.which('node'),'Node unavailable')
    def test_node(self):
        folder=self.pack()
        code="require('./static-client.cjs').germinate(process.argv[1],'jukebox').then(x=>console.log(JSON.stringify(x)))"
        out=subprocess.check_output(['node','-e',code,str(folder)],cwd=HERE)
        self.assertEqual(json.loads(out),g.scan_pack(folder,query='jukebox'))

    @unittest.skipUnless(shutil.which('git'),'Git unavailable')
    def test_local_git_date(self):
        idea=self.card('Could we resume?')
        repo=self.root/'repo'
        repo.mkdir()
        def git(*args):
            subprocess.check_call(['git','-c','user.name=Test','-c','user.email=test@example.invalid',
                                   '-c','commit.gpgsign=false',*args],cwd=repo)
        git('init','-q','-b','main')
        (repo/'state.py').write_text('def resume(): pass')
        git('add','state.py')
        git('commit','-qm','Track progress')
        intake.register(self.db,'git',repo)
        lead=g.scan(self.db,idea)['items'][0]['requirements'][0]['lead']
        self.assertEqual(lead['basis'],'observed Git tip')
        self.assertTrue(lead['date'])
