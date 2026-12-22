"""Synthetic circulation tests. No personal files, external services or live accounts."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import circulation as flow
import compost as c

HERE=Path(__file__).resolve().parent
QUESTIONS={
    'terminal':'Have we solved this before?',
    'motif':'What other explanations have we considered?',
    'humkin':'What forgotten fragments belong together?',
    'workbench':'What unfinished projects have become possible?',
    'library':'What material is ready to become a book?',
}


class Circulation(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.db=c.connect(self.root)
        self.addCleanup(self.db.close)
        for name in ('demo.json','crossings.json'):
            c.ingest(self.db,HERE/name,lambda _:None)
        self.assertEqual(len(list(self.db.execute('SELECT id FROM card'))),12)

    def save(self,*ids):
        for i in ids:
            c.save(self.db,i)

    def pack(self):
        return Path(c.export(self.db,self.root)['directory'])

    def test_five_questions(self):
        for target,q in QUESTIONS.items():
            answer=flow.ask(self.db,'auto',q,scope='archive')
            self.assertEqual(answer['consumer'],target)
            self.assertTrue(answer['items'],target)
            self.assertEqual(answer['execution'],'NONE')
            for item in answer['items']:
                self.assertTrue(item['sources'])
                for src in item['sources']:
                    self.assertEqual(flow.snapshot(self.db,src['occurrence']),src['ref'])

    def test_saved_projection_never_borrows_private_replies(self):
        self.assertEqual(flow.ask(self.db,'terminal')['items'],[])
        self.save(10)
        selected=flow.ask(self.db,'terminal','resume')['items'][0]
        self.assertEqual(selected['signals'],[])
        self.assertEqual(selected['sources'][0]['occurrence'],10)
        self.assertNotIn('That worked',json.dumps(selected))
        self.assertNotIn('Static OS',json.dumps(selected))
        self.assertFalse(flow.ask(self.db,'workbench')['items'])
        self.save(11)
        self.assertEqual(flow.ask(self.db,'terminal','resume')['items'][0]['signals'],['positive'])

    def test_terminal_matches_own_attempt(self):
        ans=flow.ask(self.db,'terminal','radio',scope='archive')
        by_occ={next(x['occurrence'] for x in it['sources'] if x['role']=='assistant'):it
                for it in ans['items']}
        self.assertIn(3,by_occ)
        self.assertEqual(by_occ[3]['signals'],['positive'])
        self.assertEqual(by_occ[2]['signals'],[])
        self.assertNotIn('That worked',json.dumps(by_occ[2]))

    def test_transfer_labels_feedback_in_another_thread(self):
        item=flow.ask(self.db,'terminal','Fileport',scope='archive')['items'][0]
        self.assertTrue(item['transfer'])
        self.assertEqual(item['signals'],['positive'])
        self.assertEqual([s['occurrence'] for s in item['sources']],[9,10,11])

    def test_workbench_dates(self):
        self.save(9,10)
        item=flow.ask(self.db,'workbench')['items'][0]
        self.assertIn('later lead',item['labels'])
        self.assertLess(item['sources'][0]['date'],item['sources'][1]['date'])
        self.db.execute('UPDATE node SET stamp=NULL WHERE t=6')
        self.assertFalse(flow.ask(self.db,'workbench')['items'])

    def test_studio_pair_and_library(self):
        self.save(1,5,6,8)
        result=flow.ask(self.db,'humkin','neglected')
        self.assertEqual(len(result['items']),1)
        self.assertIn('verse',result['items'][0]['brief'])
        self.assertNotIn('That worked',json.dumps(result))
        doc=flow.ask_pack(self.pack(),'library')['markdown']
        self.assertIn('librarian',doc)
        self.assertNotIn('That worked',doc)

    def test_portable_without_store(self):
        self.save(*range(1,13))
        pack=self.pack()
        for consumer in QUESTIONS:
            result=flow.ask_pack(pack,consumer)
            self.assertTrue(result['items'],consumer)
            self.assertNotIn('occurrence',json.dumps(result))
            self.assertNotIn('input_sha256',json.dumps(result))
            self.assertNotIn('night shift',json.dumps(result))
        (pack/'cards.jsonl').write_text('bad')
        with self.assertRaises(ValueError):
            flow.ask_pack(pack,'library')

    def test_private_return_is_idempotent_and_never_evidence(self):
        self.save(9,10,11)
        result=flow.ask_pack(self.pack(),'workbench')
        refs=flow.refs_for(result['items'][0])
        before=c.stats(self.db)
        baseline=flow.ask(self.db,'motif',scope='archive')
        request=flow.receipt('workbench',refs,'First discovery from emberpine.')
        one=flow.record(self.db,request)
        two=flow.record(self.db,flow.receipt('workbench',list(reversed(refs)),'First discovery from emberpine.'))
        self.assertEqual(one['id'],two['id'])
        self.assertTrue(one['created'])
        self.assertFalse(two['created'])
        self.assertEqual(len(flow.returns(self.db)),1)
        self.assertEqual(len(flow.returns(self.db,9)),1)
        self.assertEqual({link['occurrence'] for link in flow.returns(self.db,9)[0]['links']},{9,10})
        self.assertEqual(len(flow.returns(self.db,10)),1)
        self.assertFalse(flow.returns(self.db,11))
        self.assertEqual(c.stats(self.db),before)
        self.assertEqual(baseline,flow.ask(self.db,'motif',scope='archive'))
        self.assertFalse(c.search(self.db,'emberpine'))
        self.assertNotIn('emberpine',(self.pack()/'cards.jsonl').read_text())
        fake=copy.deepcopy(request)
        fake['refs'][0]['card']=one['id']
        with self.assertRaises(ValueError):
            flow.record(self.db,fake)

    def test_reject_changed_or_misbound_refs(self):
        a,b=flow.snapshot(self.db,9),flow.snapshot(self.db,10)
        req=flow.receipt('workbench',[a,b],'A possible lead')
        req['refs'][0]['locator']=req['refs'][1]['locator']
        with self.assertRaises(ValueError):
            flow.record(self.db,req)
        self.assertFalse(flow.returns(self.db))
        with self.assertRaises(ValueError):
            flow.record(self.db,dict(req,status='verified'))
        with self.assertRaises(ValueError):
            flow.receipt('workbench',[a],'password = demo')
        self.db.execute('UPDATE source SET complete=0')
        with self.assertRaises(ValueError):
            flow.record(self.db,flow.receipt('workbench',[a],'Attempt'))

    def test_old_pack_no_invented_links(self):
        self.save(9,10,11)
        cards=list(flow.selected(self.db))
        for card in cards:
            card['source'].pop('parent',None)
            card['source'].pop('leaf',None)
        with flow.projection(cards) as db:
            self.assertFalse(flow.answer(db,'workbench','',3,'pack')['items'])
            self.assertFalse(flow.answer(db,'terminal','',3,'pack')['items'][0]['signals'])

    def test_cli_pack_avoids_store(self):
        self.save(9,10)
        pack=self.pack()
        untouched=self.root/'unused'
        output=subprocess.check_output([sys.executable,str(HERE/'compost.py'),'--store',str(untouched),
                                        'ask','workbench','--pack',str(pack)])
        self.assertTrue(json.loads(output)['items'])
        self.assertFalse(untouched.exists())

    @unittest.skipUnless(shutil.which('node'),'node unavailable')
    def test_node_terminal_and_return(self):
        self.save(9,10,11)
        pack=self.pack()
        code="""
        const client=require('./static-client.cjs');
        (async()=>{
          const result=await client.askTerminal(process.argv[1],{
             schema:'static.human-terminal-receipt/v1', status:'complete',
             request:'resume',manifest:[{path:'DO_NOT_FORWARD.txt'}]});
          if(JSON.stringify(result).includes('DO_NOT_FORWARD'))throw Error('manifest leaked');
          console.log(JSON.stringify(client.discovery(result,0,'A local trial.')));
        })().catch(e=>{console.error(e);process.exitCode=1});
        """
        note=subprocess.check_output(['node','-e',code,str(pack)],cwd=HERE)
        result=subprocess.check_output([sys.executable,str(HERE/'compost.py'),'--store',str(self.root),
                                        'record'],input=note)
        self.assertTrue(json.loads(result)['created'])
        self.assertEqual(flow.returns(self.db,10)[0]['consumer'],'terminal')

    @unittest.skipUnless(os.environ.get('COMPOST_TEST_MOTIF')=='1','optional MOTIF')
    def test_native_case(self):
        from motif.reason_spine import analyze
        self.save(9,10,12)
        for item in flow.ask_pack(self.pack(),'motif')['items']:
            plan=analyze(item['case'])
            self.assertEqual(plan['reported_source_claims'],0)
            self.assertEqual(len(plan['remaining_hypotheses']),4)
            self.assertEqual(plan['external_action'],'NONE')
