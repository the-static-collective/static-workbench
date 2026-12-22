"""Run offline with python -m unittest -v."""
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import sources
import compost as c

DEMO=Path(__file__).with_name('demo.json')

class Compost(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.db=c.connect(self.root)
        self.addCleanup(self.db.close)
    def load(self,path=DEMO):
        return c.ingest(self.db,path,lambda msg:None)
    def test_stream_edges(self):
        objects=[{'a':'☕" {} [\\] 👋','b':{'c':'},\\\\'}},{'item':3}]
        raw=json.dumps(objects,ensure_ascii=False).encode()
        for size in range(1,40):
            with patch.object(sources,'BLOCK',size):
                self.assertEqual([o for o,_ in sources.objects(io.BytesIO(raw))],objects)
        self.assertEqual(len(list(sources.objects(io.BytesIO(b'\xef\xbb\xbf'+raw)))),2)
    def test_corrupt(self):
        for raw in (b'[{},]',b'[',b'{}{}',b'[{}{}]',b'[{}',b'{} garbage',b''):
            with self.assertRaises(ValueError):
                list(sources.objects(io.BytesIO(raw)))
    def test_resume(self):
        src=self.root/'export.zip'
        with zipfile.ZipFile(src,'w',zipfile.ZIP_DEFLATED) as z:
            z.write(DEMO,'folder/conversations-001.json')
            z.write(DEMO,'conversations_002.json')
            z.writestr('../ignored.txt','untouched')
        def interrupt(msg):
            if '2 records indexed' in msg:
                raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            c.ingest(self.db,src,interrupt,batch=2)
        self.assertEqual(c.stats(self.db)['unfinished'],1)
        self.assertEqual(self.load(src)['records'],8)
        self.assertEqual(self.load(src)['status'],'already complete')
        self.assertEqual(c.stats(self.db)['occurrences'],16)
        self.assertEqual(c.stats(self.db)['cards'],8)
        self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
    def test_path(self):
        self.load()
        x=c.search(self.db,branch='alternate')
        self.assertEqual(len(x),1)
        self.assertFalse(c.detail(self.db,x[0]['id'])['after'])
        feedback=c.search(self.db,tag='feedback',role='user')[0]
        context=c.detail(self.db,feedback['id'])['before']
        self.assertEqual([x['node'] for x in context],['q','a'])
        self.assertEqual(c.detail(self.db,context[-1]['id'],context[-1]['occurrence'])['source']['node'],'a')
    def test_search(self):
        self.load()
        self.assertEqual(len(c.search(self.db,'humkin',tag='code',role='assistant',branch='current')),1)
        self.assertEqual(c.search(self.db,'humkin',tag='idea',role='assistant'),[])
        row=c.search(self.db)[0]
        self.assertTrue(c.pollen(self.db,row['id'])['rows'])
        c.detail(self.db,row['id'],visit=True)
        self.assertNotEqual(row['id'],c.search(self.db)[0]['id'])
    def test_selection(self):
        self.load()
        i=c.search(self.db,tag='code')[0]['id']
        c.save(self.db,i,note='demo')
        self.assertEqual(len(c.search(self.db,order='saved')),1)
        folder=Path(c.export(self.db,self.root)['directory'])
        data=json.loads((folder/'cards.jsonl').read_text(encoding='utf8'))
        self.assertTrue(data['text'].startswith('def pick'))
        self.assertNotIn('That worked',str(data))
        self.assertEqual(data['source']['node'],'a')
        self.assertEqual(data['text'].encode(),(folder/'0001-code.txt').read_bytes())
        for f,h in json.loads((folder/'manifest.json').read_text()).get('sha256').items():
            self.assertEqual(sources.sha((folder/f).read_bytes()),h)
    def test_guard(self):
        src=self.root/'notes.jsonl'
        src.write_text('{"text":"password = example"}\n')
        self.load(src)
        c.save(self.db,1)
        with self.assertRaises(ValueError):
            c.export(self.db,self.root)
        self.assertEqual(list((self.root/'packs').iterdir()),[])
    def test_duplicate(self):
        self.load()
        d=json.loads(DEMO.read_text(encoding='utf8'))
        d[0]['title']='Different'
        other=self.root/'other.json'
        other.write_text(json.dumps(d))
        self.load(other)
        result=c.search(self.db,'Different',tag='code')[0]
        c.save(self.db,result['id'],result['occurrence'])
        self.assertEqual(c.search(self.db,order='saved')[0]['title'],'Different')
        self.assertEqual(c.detail(self.db,result['id'])['count'],2)
    def test_private(self):
        src=self.root/'hide.json'
        d=json.loads(DEMO.read_text(encoding='utf8'))[0]
        d['mapping']['x']['message']['metadata']={'is_visually_hidden_from_conversation':True}
        d['mapping']['a']['message']['author']['role']='tool'
        src.write_text(json.dumps(d))
        self.load(src)
        self.assertFalse(c.search(self.db,'release'))
        self.assertFalse(c.search(self.db,tag='code'))
    def test_code(self):
        body="~~~rust\r\nlet x = 1;\r\n~~~\n"
        typ,lang,a,b=next(c.fragments(body,'text'))
        self.assertEqual((typ,lang,body[a:b]),('code','rust','let x = 1;\r\n'))
    def test_consumer(self):
        import harvest
        self.load()
        for tag in ('code','humor','research'):
            c.save(self.db,c.search(self.db,tag=tag)[0]['id'])
        folder=Path(c.export(self.db,self.root)['directory'])
        self.assertEqual(len(list(harvest.cards(folder))),3)
        self.assertEqual(len(list(harvest.cards(folder,'workshop','pick'))),1)
        self.assertEqual(len(list(harvest.cards(folder,'studio','carp'))),1)
        self.assertEqual(len(list(harvest.cards(folder,'study','readers'))),1)
        (folder/'cards.jsonl').write_bytes(b'')
        with self.assertRaises(ValueError):
            list(harvest.cards(folder))
