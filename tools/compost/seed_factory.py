"""Build private, inspectable projects from a single Germination result."""
import ast
import hashlib
import json
from pathlib import Path
import re
import secrets
import shutil
import sys
import tempfile

import circulation
import germination
import harvest
import seed_lab

HERE=Path(__file__).parent
MAX=4*1024**2
JUKEBOX='9afe387c0ffeb0f534d98b5e6566ba373bf0885800c80a85255624530accb092'
DEMO={
    'retrieval':'2421e3a754f744848d19ef912f9df864eb6fa9b0556c02e1c424d017b83bb71d',
    'local operation':'a1ca5ac479634cc12108746624a04a08ac4b228d1afdd46abe0b9f3eb4de49c9',
    'resuming work':'fd6f3ed321ddb579adee216eb78ddad0289b4d2027e0d076f223634cd06225da',
    'duplicate control':'8cb43a56f5bfd17504f31abe572d262f80b33b35aa218fc950883a0ced9e8684',
    'fair rotation':'b55c02345c5e50be315f18fd459ca88de4d89d4eb4603136143e6fa0576d9725',
}
FIXTURES={
    'retrieval':(dict(titles=['Blue Sky','Midnight','Bluebird'],query='BLUE'),['Blue Sky','Bluebird']),
    'local operation':(dict(ids=['A','absent','C']),['A','C']),
    'resuming work':(dict(id='B',positions={'B':37}),37),
    'duplicate control':(dict(ids=['A','A','B','C','B']),['A','B','C']),
    'fair rotation':(dict(ids=['C','B','A'],plays={}),['A','B','C']),
    'translation':(dict(expression='2 + 3',target='integer'),5),
    'synchronization':(dict(left=['a','b'],right=['b','c'],policy='sorted union'),['a','b','c']),
    'preservation':(dict(text='One line.\nAnother.',operation='restore'),'One line.\nAnother.'),
    'captions':(dict(cues=[[0,3,'First'],[3,6,'Second']],second=4),'Second'),
    'identity':(dict(owner='A',viewer='B',action='read private entry'),False),
    'broadcast':(dict(queue=['A','B'],played=['A']),'B'),
    'publishing':(dict(title='One',format='markdown heading'),'# One'),
}
STUB='''"""Write your reviewed adapter here. Return JSON-compatible outputs for acceptance.json."""
def exercise(need, sample):
    raise NotImplementedError(need)
'''


def encode(data):
    return (json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()


def dependencies(body,language):
    """Static hints only. No module lookup, installation or code execution."""
    lang=language.lower()
    if len(body)>128000:
        return dict(status='review large source',imports=[])
    if lang in ('js','javascript','ts','typescript','jsx','tsx','mjs','cjs'):
        names=re.findall(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)['"]([^'"]{1,180})['"]""",body)
        return dict(status='JavaScript import hints',imports=sorted(set(names)))
    if lang and lang not in ('python','python3','py'):
        return dict(status='review language manually',imports=[])
    try:
        tree=ast.parse(body)
    except (SyntaxError,ValueError,RecursionError,OverflowError):
        return dict(status='review syntax or language',imports=[])
    names=set()
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            names.update(alias.name.split('.')[0] for alias in node.names)
        elif isinstance(node,ast.ImportFrom):
            names.add('.'*node.level+(node.module or '').split('.')[0])
    return dict(status='Python import hints' if lang else 'possible Python',imports=sorted(names),
                check_manually=sorted(names-sys.stdlib_module_names))


def motif_case(cases):
    tests=[dict(id=c['id'],question=c['trial'],cost=0.1 if c['need']=='integration' else 0)
           for c in cases]
    hypotheses=[dict(id='all-pass',predictions={t['id']:'yes' for t in tests})]
    for case in cases:
        hypotheses.append(dict(id='gap-'+case['id'],predictions={
            t['id']:('no' if t['id'] in (case['id'],'integration') else 'yes') for t in tests}))
    return dict(question='Which component or interface should we test next?',
                goal='Distinguish a single missing capability from a failure to combine the parts.',
                hypotheses=hypotheses,tests=tests,reports=[])


def _source(db,citation,number):
    import compost
    ref=citation['ref']
    link=circulation.resolve(db,ref)
    if link is None:
        raise ValueError('Source changed or unavailable. Refresh the board.')
    row=db.execute('SELECT kind,lang,body FROM card WHERE id=? AND flag=0',(link['id'],)).fetchone()
    if not row or compost.SUSPECT.search(row['body']):
        raise ValueError('Check the source for possible secrets before exporting.')
    raw=row['body'].encode()
    if len(raw)>MAX:
        raise ValueError('Select an excerpt under 4 MiB.')
    name=f'sources/{number:02d}-{row["kind"]}.txt'
    record=dict(path=name,ref=ref,kind=row['kind'],language=row['lang'],role=citation['role'],
                date=citation['date'],bytes=len(raw))
    if row['kind']=='code':
        record['dependencies']=dependencies(row['body'],row['lang'])
    return record,raw


def prepare(db,item,scope,native=False,*,grove=None):
    if not item['requirements']:
        raise ValueError('Choose at least one need before building a project.')
    files={}
    records=[]
    paths={}
    def include(citation):
        key=citation['ref']['locator']
        if key not in paths:
            record,raw=_source(db,citation,len(records)+1)
            records.append(record)
            paths[key]=record['path']
            files[record['path']]=raw
        return paths[key]

    include(item['idea'])
    parts=[]
    cases=[]
    questions=[]
    signatures={}
    for n,r in enumerate(item['requirements'],1):
        label=r['need']
        lead=r['lead']
        key=f'part-{n:02d}'
        part=dict(id=key,need=label,status=r['status'],clues=r['clues'],source=None,reply=None)
        if lead:
            part.update(source=include(lead['source']),terms=lead['terms'],basis=lead['basis'],
                        date=lead['date'],signal=lead['signal'])
            if lead['reply']:
                part['reply']=include(lead['reply'])
            if lead['source']['kind']=='code':
                signatures[label]=lead['source']['ref']['card']
        if r['status'] not in ('new','earlier'):
            questions.append(f'{label} ({r["status"]}) — what would resolve the gap?')
        elif label not in signatures:
            questions.append(f'{label} — which implementation produced the reported outcome?')
        sample,expected=FIXTURES.get(label,(None,None))
        if expected is None:
            questions.append(f'{label} — which input and expected result will demonstrate success?')
        cases.append(dict(id=key,need=label,trial=r['trial'],input=sample,expected=expected))
        parts.append(part)
    demo=(records[0]['ref']['card']==JUKEBOX and signatures==DEMO and len(parts)==len(DEMO))
    integration=dict(id='integration',need='integration',
                     trial='Combine the parts on one disposable input and compare the result with a known answer.',
                     input=None,expected=None)
    if demo:
        integration.update(input=dict(ids=['A','A','absent','B','C'],titles={'A':'Blue','B':'Bluebell','C':'Rain'},
                             query='blue',plays={'A':4,'B':1},positions={'B':37}),
                           expected=dict(id='B',position=37,matches=2))
    else:
        questions.append('What input and expected result will exercise the combined project end to end?')
    cases.append(integration)
    questions.append('Do the component inputs, outputs, dependencies and usage rights fit this project?')
    plan=dict(schema='static.seed/1',scope=scope,baseline=item['baseline'],sources=records,parts=parts,
              questions=questions,next_test=item['next_test'],adapter='jukebox' if demo else 'pending',
              verification='unverified',execution='NONE')
    if grove is not None:
        plan['grove']=grove
    case=motif_case(cases)
    files['motif-case.json']=encode(case)
    if native:
        from motif.reason_spine import analyze
        files['motif-plan.json']=encode(analyze(case,lenses=[dict(source='static.seed/1',
            capabilities=['two-doors'],execution='NONE',admission='NONE')]))
    files['acceptance.json']=encode(cases)
    files['implementation.py']=(HERE/'seed_jukebox.py').read_bytes() if demo else STUB.encode()
    files['lab.py']=(HERE/'seed_lab.py').read_bytes()
    if native:
        probe=json.loads(files['motif-plan.json'])['next_probe']
        plan['probe']=next((c['need'] for c in cases if probe and c['id']==probe['id']),None)
    files['README.md']=guide(plan).encode()
    fingerprints={p:hashlib.sha256(data).hexdigest() for p,data in files.items()}
    plan['id']=hashlib.sha256(encode([plan,fingerprints])).hexdigest()
    files['experiment.json']=encode(plan)
    return plan,files


def guide(plan):
    lines=['# Seed Factory 008','',
           'Read the original idea in '+plan['sources'][0]['path']+'. The full source cards in sources/ are private text.',
           'Review every excerpt before sharing. No software dependencies have been installed.',
           '', '## Requirements','']
    for part in plan['parts']:
        path=part['source'] or 'no source yet'
        lines.append(f"- {part['id']} • {part['need']} • {part['status']} • {path}")
    lines+=['','## Open questions','']+['- '+q for q in plan['questions']]
    if plan.get('probe'):
        lines+=['','## MOTIF suggestion','',f"Start with {plan['probe']} to distinguish the authored hypotheses. Tied probes use ID order."]
    lines+=['','## Germination suggestion','',plan['next_test'],'','## Run locally','',
            'Use Python 3.11+ from this directory. On Windows replace python3 with py -3.',
            'Check the initial file inventory before editing. Keep the receipt one level above this directory.',
            '', '```sh','python3 -I -B lab.py verify','```','',
            'The jukebox adapter models the fictional example using temporary files.' if plan['adapter']=='jukebox'
            else 'Write a reviewed implementation in implementation.py. The initial adapter leaves all tests pending.',
            'Review acceptance.json. Replace null expected values with concrete results and supply matching inputs.',
            'All fixtures are proposals. The adapter receives a need name and a JSON sample.',
            'The test command executes implementation.py. Review that file first. Python isolation is not a sandbox.',
            '', '```sh','python3 -I -B lab.py test','python3 -I -B lab.py snapshot > ../current.json',
            'python3 -I -B lab.py test --return-note > ../trial.return.json','```','',
            'Test exit codes are 0 for pass, 1 for failure and 2 for pending. The return command repeats the trial.',
            'Review the note before importing it via Compost record. It links to the original idea.',
            'Compare the two receipts in Human Terminal or run verify again. Hashes detect edits relative to the baseline.',
            'experiment.json holds source references, import hints and evidence links. Inspect dynamic imports manually.',
            'motif-case.json holds single-gap hypotheses. The optional motif-plan.json proposes a test. Reports start empty.']
    return '\n'.join(lines)+'\n'


def deliver(root,prepared,preview=False,expected=None):
    plan,files=prepared
    summary=dict(id=plan['id'],adapter=plan['adapter'],sources=plan['sources'],questions=plan['questions'],
                 probe=plan.get('probe'),tests=len(plan['parts'])+1,bytes=sum(map(len,files.values())),native='motif-plan.json' in files)
    if preview:
        return summary
    if expected is not None and expected!=plan['id']:
        raise ValueError('The selection changed. Preview it again.')
    parent=Path(root)/'seeds'
    if parent.is_symlink():
        raise ValueError('Use a local seeds directory.')
    parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    target=parent/('seed-'+plan['id'][:12]+'-'+secrets.token_hex(4))
    temp=Path(tempfile.mkdtemp(dir=parent))
    try:
        project=temp/'project'
        (project/'sources').mkdir(parents=True)
        for name,data in files.items():
            (project/name).write_bytes(data)
        (temp/'human-terminal-receipt.json').write_bytes(encode(seed_lab.inventory(project)))
        temp.rename(target)
    except BaseException:
        shutil.rmtree(temp,ignore_errors=True)
        raise
    return dict(summary,directory=str(target))


def build(db,root,occ,needs=None,since='',preview=False,expected=None,native=False,*,grove=None):
    if type(occ)!=int or occ<1:
        raise ValueError('Select one dated idea.')
    item=germination.scan(db,occ,needs=needs,since=since)['items'][0]
    return deliver(root,prepare(db,item,'archive',native,grove=grove),preview,expected)


def build_pack(folder,root,card,needs=None,since='',preview=False,expected=None,native=False):
    with circulation.projection(harvest.cards(folder)) as db:
        seed=db.execute('SELECT h.rowid FROM hit h JOIN card c ON c.id=h.card WHERE c.hash=?',(card,)).fetchone()
        if not seed:
            raise ValueError('Choose a card hash from the pack.')
        item=germination._scan(db,'pack',seed[0],'',needs,since,1)['items'][0]
        return deliver(root,prepare(db,item,'pack',native),preview,expected)
