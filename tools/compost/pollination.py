"""Bounded, offline cross-thread retrieval. Archive strings are always data."""
import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone

from digestion import POSITIVE, NEGATIVE, signal

# Explicit families are inspectable and easy to extend. A match is only a lead.
FAMILIES = {
    'fair rotation': 'neglected overlooked underplayed forgotten rotation rotate shuffle fairness roundrobin',
    'resuming work': 'resume resumable checkpoint checkpoints checkpointing restart interruption interrupted retry retries',
    'preservation': 'archive archival backup backups restore recovery mirror snapshots preservation reconstruction',
    'local operation': 'offline disconnected airgap standalone blackout portable',
    'duplicate control': 'duplicate duplicates deduplicate deduplication dedupe repetition repeats repeated',
    'retrieval': 'indexer indexing indexes retrieval lookup search searchable catalog catalogue',
    'translation': 'translate translating translation transpiler conversion convert compiler',
    'media encoding': 'encoder encoding bitrate codec transcoding compression hevc h264 h265',
    'broadcast': 'airplay airwaves radio broadcast broadcasting station playlist playlists',
    'rhythm': 'rhythm pulse cadence tempo percussion polyrhythm heartbeat',
    'illumination': 'lantern candle lighthouse beacon glow firefly starlight moonlight',
    'growth': 'seed seeds sprout orchard garden bloom harvest compost',
    'return': 'return homecoming reunion remembrance memory nostalgia longing',
    'performance': 'chorus refrain melody song lyrics harmony duet',
}
FAMILIES = {name: frozenset(words.split()) for name, words in FAMILIES.items()}
PROJECTS = ('HUMKIN','Static Library','Fileport','Human Terminal','Static OS','MOTIF',
            'Workbench','Black Star','Haunted Toaster','Nebula','Dogram','JAR;VIS','GHoT',
            'reLATTE','Wormhole Press','Living Ark','LOADOUT','MEMENTO')
COMMON = set('''about after again always another anything around assistant before being better
build could doing every first great hello ideas instead maybe might other please right should
something static still thanks their there these thing things think those through using which
would write yours really working looks going return function const class string false true
python print import create update without because these where wanna actually together
example source question answer problem error issue solution worked works failed tests
imagine project system version start files makes never under while wants below need'''.split())
TOKEN = re.compile(r'[^\W_]{3,40}', re.UNICODE)
CAP = 160
PER_CARD = 12
SAMPLE = 10000

def fingerprint(*fields):
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()

def project(title):
    found = [p for p in PROJECTS if re.search(r'(?<!\w)'+re.escape(p)+r'(?!\w)',title,re.I)]
    return found[0] if len(found)==1 else None

def stamp(value):
    if isinstance(value,(float,int)) and 0 < value < 253402300799:
        return value
    return None

def date(value):
    return datetime.fromtimestamp(value,timezone.utc).date().isoformat() if value else None

def features(text):
    words=Counter(w for w in TOKEN.findall(text.casefold()) if not w.isnumeric())
    groups={name:sorted(family & words.keys()) for name,family in FAMILIES.items() if family & words.keys()}
    return words,groups

def get(db,occ):
    row=db.execute("""SELECT h.rowid occurrence,h.card id,h.t,h.node,n.role,n.branch,n.stamp,
         t.cid,t.title,c.hash,c.kind,c.lang,c.flag,substr(c.body,1,?) body,length(c.body) size,
         NOT EXISTS (SELECT 1 FROM node z WHERE z.t=h.t AND z.parent=h.node) leaf
         FROM hit h JOIN thread t ON t.id=h.t JOIN source s ON t.s=s.id
         JOIN node n ON n.t=h.t AND n.node=h.node JOIN card c ON h.card=c.id
         WHERE h.rowid=? AND s.complete=1""",(SAMPLE,occ)).fetchone()
    if not row:
        raise ValueError('Choose an occurrence from a finished import.')
    d=dict(row)
    d['tags']=[r[0] for r in db.execute('SELECT label FROM tag WHERE card=?',(d['id'],))]
    d['stamp']=stamp(d['stamp'])
    d['project']=project(d['title'])
    template=' '.join(d['body'].casefold().split())
    # Collapse numbered boilerplate only for long, repetitive prose. Keep code and short
    # measurements separate. This only affects the shortlist, never stored messages.
    if len(template)>250 and d['kind']=='message' and '```' not in template:
        tokens=template.split()
        if len(set(tokens))*3 < len(tokens):
            template=re.sub(r'\b[0-9]+\b','#',template)
    d['normalized']=fingerprint(template)
    return d

def reference(d):
    keys=('id','occurrence','role','branch','title','project','tags','lang','hash','kind')
    return dict({k:d[k] for k in keys},date=date(d['stamp']),preview=d['body'][:340])

def select_terms(db,words,groups):
    # Only terms with multiple distinct cards can give literal matches.
    weighted={}
    for word in [w for w in words if len(w)>=5 and w not in COMMON][:200]:
        row=db.execute('SELECT doc FROM vocab WHERE term=?',(word,)).fetchone()
        if row and row[0]>1:
            weighted[word]=(1+math.log(min(3,words[word])))/math.log2(2+row[0])
    rare=sorted(weighted,key=lambda w:(-weighted[w],w))[:14]
    expanded=set(rare)
    for name in list(groups)[:6]:
        expanded.update(FAMILIES[name])
    return {w:weighted[w] for w in rare},sorted(expanded)

def retrieval(db,seed,terms):
    if not terms:
        return
    match=' OR '.join('"'+w+'"' for w in terms)
    # Rank distinct content first. A thousand appearances of the same card cost one slot.
    for (card,) in db.execute("""SELECT rowid FROM words WHERE words MATCH ?
                AND rowid<>? ORDER BY rank LIMIT ?""",(match,seed['id'],CAP)):
        for (occ,) in db.execute("""SELECT h.rowid FROM hit h JOIN thread t ON h.t=t.id
            JOIN source s ON s.id=t.s JOIN node n ON n.t=h.t AND n.node=h.node
            WHERE h.card=? AND s.complete=1 AND t.cid<>?
            ORDER BY (n.branch='current') DESC,h.t DESC,h.rowid LIMIT ?""",
            (card,seed['cid'],PER_CARD)):
            yield get(db,occ)

def reports(db,d):
    """Direct replies to the precise proposal, never siblings of that proposal."""
    if d['role']!='assistant':
        return [],False
    # Compare the same full proposal across completed snapshots, even for snippet seeds.
    proposal=db.execute('SELECT msg FROM node WHERE t=? AND node=?',(d['t'],d['node'])).fetchone()[0]
    rows=list(db.execute("""SELECT max(h.rowid) occurrence,n.msg id,n.branch,
        substr(c.body,1,601) body,c.flag
        FROM hit original JOIN thread t ON t.id=original.t JOIN source s ON s.id=t.s
        JOIN node parent ON parent.t=t.id AND parent.node=original.node AND parent.msg=original.card
        JOIN node n ON n.t=t.id AND n.parent=original.node JOIN card c ON c.id=n.msg
        JOIN hit h ON h.t=n.t AND h.node=n.node AND h.card=n.msg
        WHERE original.card=? AND original.node=? AND t.cid=? AND s.complete=1 AND n.role='user'
        GROUP BY n.node,n.msg ORDER BY occurrence DESC LIMIT 33""",(proposal,d['node'],d['cid'])))
    result=[]
    for r in rows[:32]:
        if not r['flag'] and (POSITIVE.search(r['body']) or NEGATIVE.search(r['body'])):
            result.append(dict(occurrence=r['occurrence'],id=r['id'],signal=signal(r['body']),branch=r['branch']))
    return result,len(rows)>32 or any(r['flag'] for r in rows)

def relation(db,a,b,weights,agroups):
    if a['cid']==b['cid'] or a['normalized']==b['normalized'] or a['flag'] or b['flag']:
        return None
    words,bgroups=features(b['body'])
    common=[w for w in weights if w in words]
    groups=sorted(agroups.keys() & bgroups.keys())
    if not common and not groups:
        return None
    proof=[dict(concept=g,left=agroups[g],right=bgroups[g]) for g in groups]
    family_words=set().union(*(FAMILIES[g] for g in groups))
    mechanisms={'fair rotation','resuming work','preservation','local operation',
                'duplicate control','retrieval','translation','media encoding'}
    distinct=len(set(groups)&mechanisms)+len(set(common)-family_words)
    cross=bool(a['project'] and b['project'] and a['project']!=b['project'])
    replies,partial=reports(db,b)
    outcomes={r['signal'] for r in replies}
    favorable=outcomes=={'positive'} and not partial
    technical=(b['kind']=='code' or 'solution' in b['tags'] or favorable or
               db.execute("""SELECT 1 FROM hit h JOIN card c ON h.card=c.id
                   WHERE h.t=? AND h.node=? AND c.kind='code' LIMIT 1""",(b['t'],b['node'])).fetchone() is not None)
    later=bool(a['stamp'] and b['stamp'] and a['stamp']<b['stamp'])
    labels=[]
    if a['leaf'] and 'idea' in a['tags'] and later and technical and distinct:
        labels.append('later lead')
    if 'problem' in a['tags'] and technical and distinct:
        labels.append('possible transfer' if cross else 'possible fix')
    if ('idea' in a['tags'] and 'idea' in b['tags'] and distinct>=2
            and a['role']==b['role']=='user' and a['branch']==b['branch']=='current'):
        labels.append('recurring idea')
    if (set(a['tags']) & {'creative','humor','idea'} and set(b['tags']) & {'creative','humor'}
            and 'feedback' not in b['tags'] and not technical):
        labels.append('creative pairing')
    if not labels:
        labels=['shared theme']
    if 'recurring idea' in labels:
        # Near-copies, including boilerplate with small edits, cannot count as recurrence.
        aw=set(TOKEN.findall(a['body'].casefold()))
        if len(aw & words.keys()) >= .88*len(aw | words.keys()):
            return None
    if a['kind']=='code' and b['kind']=='message' and a['body'].strip() in b['body']:
        return None
    if b['kind']=='code' and a['kind']=='message' and b['body'].strip() in a['body']:
        return None
    score=(sum(weights[x] for x in common)+min(len(groups),4)+
           2*(labels!=['shared theme'])+cross+favorable+(b['branch']=='current')*.25)
    return dict(target=reference(b),labels=labels,terms=common,concepts=proof,
                question=QUESTIONS[labels[0]][0],
                cross_project=cross,later=later,replies=replies,partial=partial,
                score=round(score,5),pair=fingerprint(a['cid'],a['node'],a['hash'],b['cid'],b['node'],b['hash']))

def weave(db,occ,limit=10,scope='all'):
    if not 1<=limit<=30 or scope not in ('all','projects','current'):
        raise ValueError('Invalid scope or result limit.')
    seed=get(db,occ)
    if seed['flag']:
        raise ValueError('Possible secret detected. Choose another seed.')
    words,groups=features(seed['body'])
    weights,terms=select_terms(db,words,groups)
    ranked=[]
    seen_candidates=set()
    for other in retrieval(db,seed,terms):
        # A card already in the selected snapshot adds no new fragment.
        if db.execute('SELECT 1 FROM hit WHERE t=? AND card=? LIMIT 1',
                      (seed['t'],other['id'])).fetchone():
            continue
        key=(other['cid'],other['node'],other['hash'],other['branch'])
        if key in seen_candidates:
            continue
        seen_candidates.add(key)
        if scope=='current' and other['branch']!='current':
            continue
        match=relation(db,seed,other,weights,groups)
        if match and (scope!='projects' or match['cross_project']):
            ranked.append((match,other['cid'],other['normalized']))
    result=[]
    seen_threads=set()
    seen_text=set()
    for link,cid,content in sorted(ranked,key=lambda x:(-x[0]['score'],x[0]['pair'])):
        if cid in seen_threads or content in seen_text:
            continue
        result.append(link)
        seen_threads.add(cid)
        seen_text.add(content)
        if len(result)>=limit:
            break
    return dict(schema='static.pollination/1',seed=reference(seed),links=result,
                coverage='bounded candidates',verification='unverified')

QUESTIONS={
    'later lead': ('Could the later technique remove the original obstacle?',
                   'Does the older idea still face the same constraint?',
                   'Can the later technique meet that constraint in a small trial?'),
    'possible transfer': ('Can the second project contribute a working approach to the first?',
                          'Do both projects share the same failure condition?',
                          'Does the proposed approach beat the unchanged baseline?'),
    'possible fix': ('Could this other approach help the original problem?',
                     'Can the original failure be reproduced?',
                     'Does the proposed fix change the outcome under the same conditions?'),
    'recurring idea': ('Do these two proposals describe a reusable invention?',
                       'Are their intended outcomes equivalent?',
                       'Can one small implementation satisfy both acceptance tests?'),
    'creative pairing': ('Can these fragments produce a third piece?',
                         'Does the shared image carry the same feeling in both?',
                         'Does combining them reveal a new scene, line or refrain?'),
    'shared theme': ('Is the shared theme useful beyond the words?',
                     'Do the passages describe the same underlying relationship?',
                     'Would using one change what you do with the other?')}

def pairing(db,occ,other):
    a,b=get(db,occ),get(db,other)
    words,groups=features(a['body'])
    weights,_=select_terms(db,words,groups)
    link=relation(db,a,b,weights,groups)
    if not link or db.execute('SELECT 1 FROM hit WHERE t=? AND card=? LIMIT 1',
                              (a['t'],b['id'])).fetchone():
        raise ValueError('No qualifying connection between these occurrences.')
    label=link['labels'][0]
    question,first,second=QUESTIONS[label]
    # All test outcomes are unknown until someone supplies new observations.
    case=dict(question=question,goal='Choose a small independent check before combining two archive fragments.',
              hypotheses=[dict(id=name,predictions={'1-context':x,'2-trial':y}) for name,x,y in (
                  ('transferable','yes','yes'),('similar-only','yes','no'),
                  ('unexpected-combination','no','yes'),('coincidence','no','no'))],
              tests=[dict(id='1-context',question=first),dict(id='2-trial',question=second)],
              reports=[],compost=dict(schema='static.pollination.case/1',pair=link['pair'],
                  kind=label,hashes=[a['hash'],b['hash']],execution='NONE',admission='NONE'))
    return case

def plan(db,occ,other):
    """Explicit CLI integration only. A trusted MOTIF install must be on PYTHONPATH."""
    case=pairing(db,occ,other)
    from motif.reason_spine import analyze
    result=analyze(case,lenses=[{'source':'static.pollination.case/1','admission':'NONE',
                              'execution':'NONE','capabilities':['two-doors']}])
    return dict(case=case,reasoning=result)

def propose(db,occ,limit=10,scope='all'):
    """Ask the optional native spine which question best separates pairing candidates."""
    result=weave(db,occ,limit,scope)
    links=result['links']
    if not links:
        return dict(candidates=[],reasoning=None,question=None)
    if len(links)==1:
        single=plan(db,occ,links[0]['target']['occurrence'])
        return dict(candidates=links,reasoning=single['reasoning'],question=single['case']['tests'][0]['question'])
    from motif.reason_spine import analyze
    # A yes answer selects a preference, not a truth claim about the pair.
    choices=[
        ('project','Do you want a technique from another named project?',lambda x:x['cross_project']),
        ('reply','Would you prefer to inspect a proposal that received direct feedback?',lambda x:bool(x['replies'])),
        ('later','Should the second fragment come from a later date?',lambda x:x['later']),
        ('art','Would you like to combine creative fragments?',lambda x:'creative pairing' in x['labels']),
        ('mechanism','Are you looking for a possible fix or a later technical lead?',
         lambda x:bool(set(x['labels']) & {'later lead','possible transfer','possible fix'}))]
    for concept in sorted({c['concept'] for link in links for c in link['concepts']}):
        choices.append(('theme-'+concept,f'Would you like to explore {concept}?',
                        lambda x,k=concept:any(c['concept']==k for c in x['concepts'])))
    case=dict(question='Which connection should we inspect first?',
              goal='Separate candidate pairings by an explicit human preference.',
              hypotheses=[dict(id=x['pair'],predictions={k:'yes' if test(x) else 'no'
                          for k,_,test in choices}) for x in links],
              tests=[dict(id=k) for k,_,_ in choices],reports=[])
    reasoning=analyze(case,lenses=[{'source':'static.pollination/1','admission':'NONE',
                         'execution':'NONE','capabilities':['two-doors']}])
    probe=reasoning['next_probe']
    question=next((q for k,q,_ in choices if probe and k==probe['id']),None)
    groups={'yes':[],'no':[]}
    if probe:
        for h,x in zip(case['hypotheses'],links):
            groups[h['predictions'][probe['id']]].append(x['target']['occurrence'])
    return dict(candidates=links,reasoning=reasoning,question=question,by_answer=groups)
