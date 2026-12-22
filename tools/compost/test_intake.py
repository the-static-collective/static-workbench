"""Local fixtures only. Git fixtures have their own temporary identity."""
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import catalog
import circulation
import compost
import intake


class Intake(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)
        self.store=self.root/'store'
        self.files=self.root/'input'
        self.files.mkdir()
        self.db=compost.connect(self.store)
        self.addCleanup(self.db.close)

    def register(self,kind='documents',path=None,config=None):
        return intake.register(self.db,kind,path or self.files,config)

    def test_lifecycle(self):
        path=self.files/'journal.md'
        path.write_text('The forgotten notebook')
        self.assertEqual(self.register()['counts'],{'added':1})
        path.write_text('Another lifetime')
        self.assertEqual(self.register()['counts'],{'changed':1})
        path.unlink()
        self.assertEqual(self.register()['counts'],{'missing':1})
        path.write_text('The forgotten notebook')
        self.assertEqual(self.register()['counts'],{'restored':1})
        self.assertEqual(self.register()['counts'],{'unchanged':1})
        chain=intake.history(self.db,4)
        self.assertEqual([r['state'] for r in chain],['restored','missing','changed','added'])
        self.assertEqual(chain[0]['thread'],chain[-1]['thread'])
        self.assertEqual(compost.stats(self.db)['threads'],2)
        self.assertEqual(compost.search(self.db,'lifetime')[0]['title'],'journal.md')

    def test_file_guards(self):
        (self.files/'hello.rs').write_text('fn hello() {}')
        (self.files/'.hidden.md').write_text('hiddenwitness')
        (self.files/'credentials.txt').write_text('hiddenwitness')
        (self.files/'secretless.py').write_text('hiddenwitness')
        (self.files/'data.txt').write_text('password = sample')
        (self.files/'large.txt').write_bytes(b'x'*(4*1024**2+1))
        (self.files/'bad.md').write_bytes(b'\xff\x00')
        outside=self.root/'outside.txt'
        outside.write_text('hiddenwitness')
        try:
            (self.files/'link.md').symlink_to(outside)
        except OSError:
            pass
        data=self.register()
        self.assertEqual(data['counts']['added'],1)
        self.assertEqual(data['skipped']['possible_secret'],1)
        self.assertFalse(compost.search(self.db,'hiddenwitness'))
        self.assertEqual(compost.search(self.db,'hello',tag='code')[0]['lang'],'rust')
        with self.assertRaises(ValueError):
            self.register(path=self.store)

    def test_gitbook_and_office(self):
        path=self.root/'docs.zip'
        with ZipFile(path,'w') as z:
            z.writestr('chapter/topic.md','Here is a reference')
            z.writestr('index.html','<script>secretstuff()</script><h1>Visible</h1>')
            z.writestr('../outside.md','secretstuff')
        self.register(path=path)
        self.assertTrue(compost.search(self.db,'visible'))
        self.assertFalse(compost.search(self.db,'secretstuff'))
        self.assertFalse((self.root/'outside.md').exists())
        with ZipFile(self.files/'notes.docx','w') as z:
            z.writestr('word/document.xml','<doc><p>One paragraph</p></doc>')
        with ZipFile(self.files/'poem.odt','w') as z:
            z.writestr('content.xml','<doc><p>Second verse</p></doc>')
        self.assertEqual(self.register()['counts']['added'],2)
        self.assertTrue(compost.search(self.db,'paragraph'))

    def test_public_style_shape_and_song_edits(self):
        p=self.files/'songs.json'
        song=dict(id='one',title='Lighthouse',metadata=dict(duration=12,style='acoustic',lyrics='orchard'),
                  play_count=1,song_url='https://example.test/unused')
        second=dict(song,id='two',metadata=dict(style='folk',lyrics='Rainfall'),parent_id='one')
        p.write_text(json.dumps(dict(items=[song,second],next_cursor='omitted')))
        shape=catalog.shape(p)
        self.assertEqual(shape['mapping']['style'],'metadata.style')
        self.assertNotIn('Lighthouse',json.dumps(shape))
        self.assertEqual(self.register('catalog',p)['counts']['added'],2)
        self.assertEqual(len(compost.search(self.db,'Lighthouse',tag='creative')),2)
        self.assertFalse(compost.search(self.db,'unused'))
        self.assertEqual(intake.lineage(self.db,2)['related'][0]['occurrence'],1)
        self.assertEqual(intake.lineage(self.db,1)['related'][0]['relation'],'child')
        song['play_count']=400
        p.write_text(json.dumps([second,song]))
        self.assertEqual(self.register('catalog',p)['counts'],{'unchanged':2})
        song['metadata']['lyrics']='morning blue'
        p.write_text(json.dumps([song]))
        self.assertEqual(self.register('catalog',p)['counts'],{'changed':1,'missing':1})
        self.assertTrue(compost.search(self.db,'orchard'))
        self.assertTrue(compost.search(self.db,'morning'))
        self.assertEqual(len(intake.history(self.db,3)),2)
        self.assertFalse(intake.lineage(self.db,1)['current'])
        self.assertTrue(intake.lineage(self.db,3)['current'])
        self.assertEqual(intake.lineage(self.db,3)['related'],[])

    def test_mapping_zip_and_no_partial_corrupt_import(self):
        p=self.files/'bundle.zip'
        config=dict(member='songs.json',root='library.entries',
                    fields={'id':'track.key','title':'track.name','lyrics':'words'})
        def replace(data):
            with ZipFile(p,'w') as z:
                z.writestr('more.json','[]')
                z.writestr('songs.json',json.dumps({'library':{'entries':data}}))
        track=dict(track=dict(key='x',name='Demo'),words='echo')
        replace([track])
        self.assertEqual(catalog.shape(p)['count'],2)
        self.register('catalog',p,config)
        replace([dict(track,words='invalidsong'),track])
        self.assertIn('error',intake.refresh(self.db)[0])
        self.assertFalse(compost.search(self.db,'invalidsong'))
        self.assertEqual(len(intake.changes(self.db)),1)
        self.assertTrue(compost.search(self.db,'echo'))
        replace([dict(track,words='recovered')])
        self.assertEqual(intake.refresh(self.db)[0]['counts']['changed'],1)

    def test_delimited_and_json_lines(self):
        for suffix,content in [('csv','Song ID,Title,Lyrics\n1,One,"first\nsecond"'),
                               ('tsv','id\ttitle\n2\tTwo'),('jsonl','{"id":3,"title":"Three"}')]:
            p=self.files/('music.'+suffix)
            p.write_text(content)
            self.assertEqual(self.register('catalog',p)['counts'],{'added':1})
        self.assertEqual(compost.stats(self.db)['cards'],3)

    def test_ambiguous_lists_require_selection(self):
        p=self.files/'songs.json'
        song=dict(id='one',title='Hidden song')
        p.write_text(json.dumps(dict(tracks=[song],items=[dict(song,title='Chosen song')])))
        self.assertEqual(catalog.shape(p)['roots'],['items','tracks'])
        with self.assertRaises(ValueError):
            self.register('catalog',p)
        self.assertFalse(intake.feeds(self.db)[0]['enabled'])
        self.register('catalog',p,dict(root='items'))
        self.assertFalse(compost.search(self.db,'Hidden'))
        self.assertTrue(compost.search(self.db,'Chosen'))

    def test_backup_deltas(self):
        old=[{'id':'1','title':'chat','mapping':{'x':{'message':{'author':{'role':'user'},
             'content':{'parts':['original']}}}}}]
        p=self.files/'a.zip'
        with ZipFile(p,'w') as z:
            z.writestr('conversations.json',json.dumps(old))
        with redirect_stderr(io.StringIO()):
            self.register('backup')
            with ZipFile(self.files/'b.zip','w') as z:
                z.writestr('conversations-001.json',json.dumps(old+[dict(old[0],id='2')]))
            result=intake.refresh(self.db)[0]
        self.assertEqual(result['counts']['indexed_threads'],1)
        self.assertEqual(result['counts']['reused_threads'],1)
        self.assertEqual(compost.stats(self.db)['occurrences'],2)
        self.assertEqual(intake.lineage(self.db,1)['reused'],1)
        with patch('sources.digest',side_effect=AssertionError('rehash')):
            self.assertEqual(intake.refresh(self.db,fast=True)[0]['counts'],{'unchanged':2})
        self.assertEqual(self.db.execute('SELECT count(*) FROM repeat_threads').fetchone()[0],1)
        old[0]['mapping']['x']['message']['content']['parts']=['revised']
        with ZipFile(self.files/'c.zip','w') as z:
            z.writestr('conversations.json',json.dumps(old))
        with redirect_stderr(io.StringIO()):
            update=intake.refresh(self.db)[0]
        self.assertEqual(update['counts']['indexed_threads'],1)
        self.assertEqual(update['counts']['reused_threads'],0)
        self.assertTrue(compost.search(self.db,'original'))
        self.assertTrue(compost.search(self.db,'revised'))

    def test_return_inbox_does_not_become_evidence(self):
        p=self.files/'journal.md'
        p.write_text('Memory source')
        self.register()
        inbox=self.root/'inbox'
        inbox.mkdir()
        ref=circulation.snapshot(self.db,1)
        data=circulation.receipt('library',[ref],'derivedexperiment')
        (inbox/'a.return.json').write_text(json.dumps(data))
        (inbox/'b.return.json').write_text('{}')
        with self.assertRaises(ValueError):
            self.register('returns',inbox)
        self.assertFalse(circulation.returns(self.db))
        (inbox/'b.return.json').write_text(json.dumps(data))
        self.register('returns',inbox)
        self.assertEqual(len(circulation.returns(self.db)),1)
        self.assertFalse(compost.search(self.db,'derivedexperiment'))
        self.assertEqual(compost.stats(self.db)['cards'],1)

    def test_watch_pause_and_error_isolation(self):
        p=self.files/'entry.txt'
        p.write_text('x')
        self.register()
        other=self.root/'second'
        other.mkdir()
        self.register(path=other)
        p.unlink()
        self.files.rmdir()
        (other/'page.md').write_text('observed')
        results=intake.refresh(self.db)
        self.assertIn('error',results[0])
        self.assertEqual(results[1]['counts']['added'],1)
        cmd=[sys.executable,str(Path(__file__).with_name('compost.py')),'--store',str(self.store)]
        subprocess.check_output(cmd+['pause','1'])
        data=json.loads(subprocess.check_output(cmd+['watch','--cycles','1']))
        self.assertEqual([x['feed'] for x in data['sources']],[2])

    @unittest.skipUnless(shutil.which('git'),'Git unavailable')
    def test_repository(self):
        def git(*args):
            return subprocess.check_output(['git','-c','user.name=Compost Test','-c','user.email=fixture@example.invalid',
                '-c','commit.gpgsign=false',*args],cwd=self.files).decode().strip()
        git('init','-q','-b','main')
        f=self.files/'one.py'
        f.write_text("print('versionone')")
        git('add','one.py')
        git('commit','-qm','First observation')
        first=git('rev-parse','HEAD')
        git('checkout','-qb','other')
        f.write_text("print('versiontwo')")
        git('commit','-qam','Second observation')
        git('checkout','-q','main')
        f.write_text('uncommitted')
        self.register('git')
        self.assertTrue(compost.search(self.db,'versiontwo',tag='code'))
        self.assertFalse(compost.search(self.db,'uncommitted'))
        self.assertEqual(git('branch','--show-current'),'main')
        self.assertEqual(f.read_text(),'uncommitted')
        events=intake.changes(self.db)
        self.assertTrue(any(first in e['detail'].get('parents',[]) for e in events))
        self.assertEqual(len(events),6)
        self.assertEqual(self.register('git')['counts'],{'unchanged':2})
        git('branch','-D','other')
        self.assertEqual(self.register('git')['counts']['missing'],2)
        self.assertTrue(compost.search(self.db,'versiontwo',tag='code'))
        git('commit','-qam','New branch tip')
        new=self.register('git')
        self.assertEqual(new['counts']['added'],1)
        self.assertEqual(new['counts']['changed'],2)
