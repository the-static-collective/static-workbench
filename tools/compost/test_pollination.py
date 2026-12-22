import json
import os
from pathlib import Path
import tempfile
import unittest

import compost
import pollination as p


def thread(cid,title,body,stamp=100,role='user',replies=()):
    def node(role,body,parent=None):
        return dict(parent=parent,message=dict(author=dict(role=role),create_time=stamp,
                                                content=dict(parts=[body])))
    mapping={'main':node(role,body)}
    for i,reply in enumerate(replies):
        mapping[str(i)]=node('user',reply,'main')
    return dict(id=cid,title=title,mapping=mapping,current_node='0' if replies else 'main')


class PairTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=compost.connect(self.root)
        self.addCleanup(self.db.close)
        self.seed=thread('a','Fileport / repairs','What if a broken upload could resume after a blackout?')
        self.fix=thread('b','Static OS / recovery','Try a checkpoint for standalone recovery.',200,
                        'assistant',['That worked!'])
        self.idea=thread('c','Human Terminal / plan','Could we restart disconnected jobs from the last checkpoint?')
        self.load([self.seed,self.fix,self.idea])
    def load(self,rows):
        source=self.root/'data.json'
        source.write_text(json.dumps(rows))
        compost.ingest(self.db,source,lambda _:None)
    def test_transfer_no_shared_words(self):
        result=p.weave(self.db,1,scope='projects')
        b=next(x for x in result['links'] if x['target']['project']=='Static OS')
        self.assertEqual(b['terms'],[])
        self.assertEqual(b['labels'],['later lead','possible transfer'])
        self.assertEqual(b['replies'][0]['signal'],'positive')
        self.assertEqual({c['concept'] for c in b['concepts']},{'resuming work','local operation'})
    def test_dates(self):
        self.db.execute('UPDATE node SET stamp=NULL WHERE t=2')
        self.assertNotIn('later lead',p.pairing(self.db,1,2)['compost']['kind'])
        self.db.execute('UPDATE node SET stamp=40 WHERE t=2')
        self.assertEqual(p.pairing(self.db,1,2)['compost']['kind'],'possible transfer')
    def test_recurrence(self):
        self.assertEqual(p.pairing(self.db,1,4)['compost']['kind'],'recurring idea')
        self.db.execute("UPDATE node SET branch='alternate' WHERE t=3")
        self.assertFalse(any(x['target']['id']==4 for x in p.weave(self.db,1,scope='current')['links']))
        self.assertNotEqual(p.pairing(self.db,1,4)['compost']['kind'],'recurring idea')
    def test_duplicate_snapshots_and_copies(self):
        initial=p.weave(self.db,1)
        self.load([self.fix,self.idea,self.seed,
                   thread('cloned','Workbench','WHAT IF a broken upload could RESUME after a blackout?')])
        repeat=p.weave(self.db,1)
        self.assertEqual([x['pair'] for x in initial['links']],[x['pair'] for x in repeat['links']])
        self.assertEqual(sum(len(x['replies']) for x in repeat['links']),1)
    def test_revision_of_feedback(self):
        self.load([thread('b','Static OS / recovery','Try a checkpoint for standalone recovery.',200,
                          'assistant',['It failed'])])
        result=p.weave(self.db,1)
        self.assertEqual(sorted(r['signal'] for x in result['links'] for r in x['replies']),
                         ['negative','positive'])
    def test_no_sibling_feedback(self):
        self.db.execute("UPDATE node SET parent=NULL WHERE t=2 AND role='user'")
        self.assertFalse(any(x['replies'] for x in p.weave(self.db,1)['links']))
    def test_scope_and_boundaries(self):
        self.load([thread('a','HUMKIN','Imagine a duplicate checkpoint.'),
                   thread('d','Unknown project','An offline checkpoint tool'),
                   thread('e','MOTIF','password = this is a checkpoint'),
                   thread('f','MOTIF','A disconnected clock')])
        self.db.execute('UPDATE source SET complete=0 WHERE id=2')
        self.assertEqual(len(p.weave(self.db,1)['links']),2)
        self.db.execute('UPDATE source SET complete=1 WHERE id=2')
        self.assertEqual(len(p.weave(self.db,1,scope='projects')['links']),3)
        with self.assertRaises(ValueError):
            p.pairing(self.db,1,5)
        with self.assertRaises(ValueError):
            p.weave(self.db,7)
        with self.assertRaises(ValueError):
            p.pairing(self.db,1,999)
    def test_hand_off(self):
        case=p.pairing(self.db,1,2)
        self.assertEqual(case['reports'],[])
        for text in ('Fileport','checkpoint','That worked','blackout','Static OS'):
            self.assertNotIn(text,json.dumps(case))
    def test_creative(self):
        self.load([thread('poet','Verse','Imagine a poem for a lantern.'),
                   thread('studio','Album','A chorus about the beacon on the hill.')])
        result=p.weave(self.db,5)
        self.assertEqual(result['links'][0]['labels'],['creative pairing'])
        self.assertFalse(result['links'][0]['terms'])
    def test_numbered_templates(self):
        self.load([thread(str(i),'System',f'Record {i} '+('offline backup record '*50)) for i in range(15)])
        rows=p.weave(self.db,1)['links']
        self.assertEqual(len([x for x in rows if x['target']['title']=='System']),1)
        self.assertEqual(len(compost.search(self.db,'record')),15)

    def test_negative_control(self):
        self.load([thread('other','Workbook','A silver spoon beneath the sea')])
        self.assertEqual(p.weave(self.db,5)['links'],[])
    @unittest.skipUnless(os.environ.get('COMPOST_TEST_MOTIF')=='1','optional MOTIF')
    def test_native(self):
        result=p.plan(self.db,1,2)['reasoning']
        self.assertEqual(len(result['remaining_hypotheses']),4)
        self.assertTrue(result['next_voluntary_question']['requires_opt_in'])
        proposal=p.propose(self.db,1)
        self.assertTrue(proposal['question'])
        self.assertTrue(all(proposal['by_answer'].values()))
        self.assertEqual(proposal['reasoning']['external_action'],'NONE')
        self.assertEqual(proposal['reasoning']['reported_source_claims'],0)
