import json
from pathlib import Path
import tempfile
import unittest

import compost
from digestion import discover, trail, signal, motif_case

def thread(cid, title, turns):
    mapping={}
    for key,parent,role,body in turns:
        mapping[key]={'parent':parent,'message':{'author':{'role':role},'content':{'parts':[body]}}}
    return {'id':cid,'title':title,'mapping':mapping,'current_node':turns[-1][0]}

class Digestion(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.db=compost.connect(root)
        self.addCleanup(self.db.close)
        self.input=root/'synthetic.json'
        self.first=thread('one','Radio',[
            ('q',None,'user','Queue repeats in the orchard player'),
            ('a','q','assistant','Try the clock'),
            ('bad','a','user','It failed'),
            ('b','bad','assistant','Try a rotation\n```py\nprint(3)\n```'),
            ('other','q','assistant','Try this abandoned alternative'),
            ('fork','other','user','That worked!'),
            ('ok','b','user','That worked!')])
        second=thread('two','Books',[
            ('q',None,'user','Help!'),
            ('a','q','assistant','Tests passed'),
            ('ok','a','user','That worked!')])
        third=thread('three','Music',[('i',None,'user','What if we make a piano from spoons?')])
        self.input.write_text(json.dumps([self.first,second,third]))
        compost.ingest(self.db,self.input,lambda _:None)

    def test_branch(self):
        rows=discover(self.db,'feedback','orchard',branch='current')
        self.assertEqual(len(rows),2)
        winner=next(x for x in rows if x['preview']=='That worked!')
        path=trail(self.db,winner['occurrence'])['steps']
        self.assertEqual([s['node'] for s in path],['q','a','bad','b','ok'])
        self.assertEqual(path[2]['signal'],'negative')
        self.assertEqual(path[-1]['signal'],'positive')
        self.assertEqual(path[-1]['reply_to'],path[-2]['occurrence'])
        self.assertEqual(path[-2]['code'][0]['lang'],'py')
        self.assertEqual(len(discover(self.db,'feedback',branch='alternate')),1)

    def test_repeat(self):
        rows=[r for r in discover(self.db) if r['preview']=='That worked!']
        self.assertEqual(len({r['id'] for r in rows}),1)
        self.assertEqual(len({r['occurrence'] for r in rows}),3)
        cases=[motif_case(self.db,r['occurrence']) for r in rows]
        self.assertEqual(len({x['compost']['pair'] for x in cases}),3)
        self.assertEqual(len({x['reports'][0]['source_root'] for x in cases}),2)
        self.assertNotIn('That worked',json.dumps(cases))
        self.assertTrue(all(x['reports'][0]['status']=='reported' for x in cases))

    def test_ideas_and_history(self):
        self.assertEqual([r['title'] for r in discover(self.db,'loose')],['Music'])
        self.assertEqual(len(discover(self.db,'history','orchard')),7)
        self.assertEqual(len(discover(self.db,'feedback','Books')),1)
        self.assertFalse(discover(self.db,'feedback',role='assistant'))
        with self.assertRaises(ValueError):
            motif_case(self.db,discover(self.db,'loose')[0]['occurrence'])

    def test_uncertainty(self):
        for text in ('That worked?', 'If that worked', 'I thought it worked', '“It worked”', 'Maybe it failed'):
            self.assertEqual(signal(text),'unclear')
        self.assertEqual(signal('That worked but it broke again'),'mixed')
        self.assertEqual(signal('It didn’t work'),'negative')

    def test_cycle(self):
        occ=discover(self.db,'feedback','Books')[0]['occurrence']
        t=trail(self.db,occ)['source']['t']
        self.db.execute("UPDATE node SET parent='ok' WHERE t=? AND node='a'",(t,))
        self.assertEqual(trail(self.db,occ)['boundary'],'cycle')
        with self.assertRaises(ValueError):
            motif_case(self.db,occ)

    def test_native_if_provided(self):
        # Optional explicit integration test. No remote downloads or imports during discovery.
        import os
        if os.environ.get('COMPOST_TEST_MOTIF')!='1':
            self.skipTest('Set COMPOST_TEST_MOTIF=1 with a trusted MOTIF on PYTHONPATH')
        from motif.reason_spine import analyze
        for r in discover(self.db):
            result=analyze(motif_case(self.db,r['occurrence']))
            self.assertEqual(result['external_action'],'NONE')
            self.assertEqual(len(result['remaining_hypotheses']),4)
            self.assertIn(result['next_probe']['id'],('baseline','with-change'))
            self.assertFalse(result['declared_reviewed_observations_not_authenticated_truth'])
