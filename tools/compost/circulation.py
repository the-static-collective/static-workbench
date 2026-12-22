"""Static Compost 004. Offline question and return protocol for local consumers."""
from contextlib import contextmanager
from contextlib import nullcontext
import hashlib
import json
import re
import sqlite3

import harvest
import pollination as pollen

CONSUMERS = ('terminal','motif','humkin','workbench','library')
LIMIT = 8
WINDOW = 60
RETURNS = """
CREATE TABLE IF NOT EXISTS discoveries (
    id TEXT PRIMARY KEY, consumer TEXT NOT NULL, note TEXT NOT NULL,
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS discovery_sources (
    discovery TEXT NOT NULL REFERENCES discoveries(id),
    card_hash TEXT NOT NULL, locator TEXT NOT NULL,
    PRIMARY KEY(discovery,card_hash,locator)
);
CREATE INDEX IF NOT EXISTS discovery_origins ON discovery_sources(card_hash,locator);
"""
STOP = set("""a an the my our do does did can could what would should how where when why
have has had ever before again already this that about for from help with suggest find me
we you are any some old other use used like which together could solved solve possible
ideas fragments project projects something there been past show give please""".split())


def route(question):
    """Deterministic, editable routing. The caller can always supply an explicit consumer."""
    for target,pattern in (
        ('library',r'book|chapter|manuscript|publish|essay|reading list'),
        ('humkin',r'chorus|song|lyric|joke|poem|melody|creative|album|belong together'),
        ('motif',r'explanation|hypothes|evidence|alternative|counterexample|reasoning'),
        ('workbench',r'unfinished|revisit|resurrect|became possible|later lead|abandoned')):
        if re.search(pattern,question,re.I):
            return target
    return 'terminal'


def root_ref(card, source):
    # Bind to an exact exported occurrence, including the full conversation token.
    return {'card':card,'locator':pollen.fingerprint(
        source['origin'],source['member'],source['idx'],source['token'],
        source['cid'],source['node'],source['start'],source['end'])}


def snapshot(db, occ):
    row=db.execute("""SELECT c.hash,t.origin,t.member,t.idx,t.token,t.cid,h.node,h.start,h.end
        FROM hit h JOIN card c ON c.id=h.card JOIN thread t ON t.id=h.t JOIN source s ON s.id=t.s
        WHERE h.rowid=? AND s.complete=1 AND c.flag=0""",(occ,)).fetchone()
    if not row:
        raise ValueError('Unavailable or flagged source.')
    return root_ref(row['hash'],row)


def selected(db):
    import compost
    for i,occ in db.execute('SELECT id,pick FROM card WHERE saved=1 AND flag=0 ORDER BY id'):
        d=compost.detail(db,i,occ)
        if d['source']['complete'] and d['source']['occurrence']==occ:
            yield dict(compost.for_pack(db,d),_local=occ,_id=i)


@contextmanager
def projection(records):
    """Rebuild a temporary search graph from selected cards only. No original titles."""
    import compost
    db=sqlite3.connect(':memory:')
    db.row_factory=sqlite3.Row
    try:
        db.executescript(compost.SCHEMA)
        db.execute("INSERT INTO source(id,complete) VALUES(1,1)")
        db.execute("CREATE TEMP TABLE original(hit INTEGER PRIMARY KEY,occ INTEGER,leaf INTEGER,local_id INTEGER)")
        threads={}
        for record in records:
            if record['schema']!='static.compost/1' or record['kind'] not in ('code','message'):
                raise ValueError('Invalid pack record.')
            text=record['text']
            if compost.SUSPECT.search(text):
                continue
            expected=hashlib.sha256(json.dumps([record['kind'],record['language'],text],
                      ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            if expected!=record['id']:
                raise ValueError('Card identity mismatch.')
            src=record['source']
            thread_key=tuple(src[f] for f in ('origin','member','idx','token','cid'))
            if thread_key not in threads:
                threads[thread_key]=db.execute("""INSERT INTO thread(s,origin,member,idx,token,cid,title)
                      VALUES(1,?,?,?,?,?,'Selected excerpt')""",thread_key).lastrowid
            t=threads[thread_key]
            i=compost.add_card(db,record['kind'],record['language'],text)
            occ=db.execute('INSERT INTO hit VALUES(?,?,?,?,?)',
                           (i,t,src['node'],src['start'],src['end'])).lastrowid
            db.execute('INSERT INTO original VALUES(?,?,?,?)',(occ,record.get('_local'),src.get('leaf'),record.get('_id')))
            # Keep the enclosing message as the reply target when both it and code are selected.
            db.execute("""INSERT INTO node VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(t,node) DO UPDATE SET msg=CASE WHEN ?='message' THEN excluded.msg ELSE msg END""",
                (t,src['node'],src.get('parent'),src['role'],src['stamp'],src['branch'],i,record['kind']))
        db.commit()
        yield db
    finally:
        db.close()


def ask_pack(folder,consumer,question='',limit=4):
    with projection(harvest.cards(folder)) as db:
        return answer(db,consumer,question,limit,'pack')


def ask(db,consumer,question='',limit=4,scope='saved'):
    if scope=='archive':
        return answer(db,consumer,question,limit,scope)
    if scope!='saved':
        raise ValueError('Choose saved or archive.')
    with projection(selected(db)) as view:
        return answer(view,consumer,question,limit,scope)


def seeds(db,consumer,question):
    """Use body and local title matches, with bounded vocabulary expansion."""
    tokens=list(dict.fromkeys(w for w in re.findall(r'[^\W_]{3,40}',question.casefold()) if w not in STOP))[:12]
    # Treat generic questions as a request to browse the corresponding view.
    generic=set('book chapter manuscript publish essay reading list chorus song lyrics joke poem melody creative album belong explanations evidence alternatives reasoning unfinished revisit resurrect possible abandoned become material ready considered forgotten technique'.split())
    specific=[w for w in tokens if w not in generic]
    if specific:
        tokens=specific
    elif not set(tokens)-generic:
        tokens=[]
    conditions=['s.complete=1','c.flag=0']
    parameters=[]
    if consumer=='workbench':
        conditions+=["n.role='user'","EXISTS(SELECT 1 FROM tag WHERE card=c.id AND label='idea')"]
    elif consumer=='humkin':
        conditions+=["c.kind='message'","EXISTS(SELECT 1 FROM tag WHERE card=c.id AND label IN ('creative','humor','idea'))"]
    elif consumer=='library':
        conditions+=["c.kind='message'","length(c.body)>=60",
                     "NOT EXISTS(SELECT 1 FROM tag WHERE card=c.id AND label='feedback')",
                     "NOT EXISTS(SELECT 1 FROM hit z JOIN card x ON x.id=z.card WHERE z.t=h.t AND z.node=h.node AND x.kind='code')"]
    elif consumer=='terminal':
        conditions+=["(c.kind='code' OR EXISTS(SELECT 1 FROM tag WHERE card=c.id AND label IN ('problem','solution','feedback')))"]
    priority=''
    if tokens:
        expanded=set(tokens)
        for family in pollen.FAMILIES.values():
            if family.intersection(tokens):
                expanded.update(family)
        query=' OR '.join('"'+w+'"' for w in sorted(expanded))
        conditions.append("""(c.id IN (SELECT rowid FROM words WHERE words MATCH ?)
                   OR t.id IN (SELECT rowid FROM titles WHERE titles MATCH ?))""")
        parameters.extend([query,query])
        # A rare exact project name should survive even when the family is very broad.
        literal=' OR '.join('"'+w+'"' for w in tokens)
        priority='''max(c.id IN (SELECT rowid FROM words WHERE words MATCH ?)
                        OR t.id IN (SELECT rowid FROM titles WHERE titles MATCH ?)) DESC,'''
        parameters.extend([literal,literal])
    # The shortlist collapses repeated snapshots by content rather than counting copies.
    sql="""SELECT max(h.rowid) occ FROM hit h JOIN card c ON h.card=c.id
        JOIN thread t ON h.t=t.id JOIN source s ON s.id=t.s
        JOIN node n ON n.t=h.t AND n.node=h.node WHERE """+' AND '.join(conditions)+"""
        GROUP BY c.id ORDER BY """+priority+"""c.visits, c.seen, c.id LIMIT ?"""
    ranked=[]
    for row in db.execute(sql,(*parameters,WINDOW)):
        d=pollen.get(db,row['occ'])
        found=set(re.findall(r'[^\W_]+',(d['body']+' '+d['title']).casefold()))
        score=sum(w in found for w in tokens)
        score+=.15*(d['branch']=='current')+.2*('problem' in d['tags'])
        ranked.append((score,d))
    return [d for score,d in sorted(ranked,key=lambda x:-x[0])]


def cite(db,d,scope):
    ref=snapshot(db,d['occurrence'])
    out=dict(ref=ref,role=d['role'],branch=d['branch'],kind=d['kind'],language=d['lang'],
             date=pollen.date(d['stamp']),labels=d['tags'],excerpt=d['body'][:650],
             clipped=d['size']>650)
    if scope=='archive':
        out.update(occurrence=d['occurrence'],id=d['id'],title=d['title'])
    elif scope=='saved':
        occ,i=db.execute('SELECT occ,local_id FROM original WHERE hit=?',(d['occurrence'],)).fetchone()
        out.update(occurrence=occ,id=i)
    return out


def neighborhood(db,d):
    """Recover one proposal and its own direct human replies. No sibling splicing."""
    t,node=d['t'],d['node']
    if d['role']=='assistant':
        yield d
        return
    if d['role']=='user' and 'feedback' in d['tags']:
        condition='n.node=(SELECT parent FROM node WHERE t=? AND node=?)'
        params=(t,t,node)
    else:
        condition='n.parent=?'
        params=(t,node)
    rows=db.execute("""SELECT h.rowid FROM node n JOIN hit h ON n.t=h.t AND n.node=h.node
        JOIN card c ON c.id=h.card WHERE n.role='assistant' AND c.flag=0 AND n.t=? AND """
        +condition+" ORDER BY (n.branch='current') DESC,(c.kind='code') DESC,h.rowid LIMIT 6",params)
    for r in rows:
        yield pollen.get(db,r[0])


def terminal(db,d,allow_transfer):
    proposals=list(neighborhood(db,d))
    transfer=False
    if not proposals and allow_transfer and d['role']=='user' and 'problem' in d['tags']:
        links=pollen.weave(db,d['occurrence'],limit=8)['links']
        proposals=[pollen.get(db,x['target']['occurrence']) for x in links
                   if x['target']['role']=='assistant' and
                   set(x['labels']) & {'possible fix','possible transfer'}]
        transfer=True
    for candidate in proposals:
        replies,partial=pollen.reports(db,candidate)
        sequence=[candidate]
        if d['role']=='user' and 'feedback' not in d['tags']:
            sequence.insert(0,d)
        sequence.extend(pollen.get(db,r['occurrence']) for r in replies[:4])
        signals=sorted({r['signal'] for r in replies})
        heading='Reported '+', '.join(signals) if signals else 'Candidate without a matched report'
        if transfer:
            heading='Other thread · '+heading
        yield heading,sequence,dict(transfer=transfer,signals=signals,more_replies=partial or len(replies)>4,
                                    check='Reproduce the failure and compare the candidate against the unchanged baseline.')


def linked(db,d,consumer,scope):
    if consumer=='workbench':
        if not d['leaf']:
            return
        if scope!='archive':
            original=db.execute('SELECT leaf FROM original WHERE hit=?',(d['occurrence'],)).fetchone()
            if not original or original[0]!=1:
                return
    for link in pollen.weave(db,d['occurrence'],limit=16)['links']:
        b=pollen.get(db,link['target']['occurrence'])
        if consumer=='workbench' and 'later lead' not in link['labels']:
            continue
        if consumer=='humkin' and ('creative pairing' not in link['labels'] or 'feedback' in d['tags']):
            continue
        common=dict(labels=link['labels'],concepts=[c['concept'] for c in link['concepts']],
                    terms=link['terms'],question=link['question'])
        if consumer=='motif':
            common['case']=pollen.pairing(db,d['occurrence'],b['occurrence'])
            heading='Compare two explanations'
        elif consumer=='humkin':
            theme=', '.join(common['concepts'] or common['terms'])
            common['brief']=f'Use the first fragment as a verse and answer it with the second as a refrain. Listen for {theme}.'
            heading='Verse and refrain'
        else:
            common['check']='Identify the original obstacle and test the later technique on a small example.'
            heading='An unanswered idea and a later technique'
        yield heading,[d,b],common


def answer(db,consumer,question,limit,scope):
    if not isinstance(question,str) or len(question)>500 or type(limit)!=int or not 1<=limit<=LIMIT:
        raise ValueError('Ask up to 500 characters and request 1–8 results.')
    if consumer=='auto':
        consumer=route(question)
    if consumer not in CONSUMERS:
        raise ValueError('Unknown consumer.')
    items=[]
    seen=set()
    candidates=seeds(db,consumer,question)
    for index,d in enumerate(candidates[:12 if consumer in ('workbench','humkin','motif') else WINDOW]):
        if consumer=='terminal':
            rows=terminal(db,d,index<4)
        elif consumer=='library':
            rows=[('Reading excerpt',[d],dict(words=len(d['body'].split()),sampled=d['size']>pollen.SAMPLE))]
        else:
            rows=linked(db,d,consumer,scope)
        for heading,parts,extra in rows:
            if consumer=='terminal':
                key=next(x['hash'] for x in parts if x['role']=='assistant')
            else:
                key=tuple(sorted(x['normalized'] for x in parts))
            if key in seen:
                continue
            seen.add(key)
            citations=[cite(db,x,scope) for x in parts]
            items.append(dict(heading=heading,sources=citations,**extra))
            if len(items)>=limit:
                break
        if len(items)>=limit:
            break
    result=dict(schema='static.circulation/1',scope=scope,consumer=consumer,items=items,
                status='unverified',coverage='bounded',execution='NONE')
    if consumer=='library':
        # Indented blocks keep manuscript fragments literal in ordinary Markdown.
        pages=['# Private reading draft','Unverified excerpts for editorial review.']
        for i,item in enumerate(items,1):
            citation=item['sources'][0]
            pages.append(f"## {i}. {citation['role']} · {citation['ref']['card'][:12]}")
            pages.append('\n'.join('    '+line for line in citation['excerpt'].splitlines()))
        result['markdown']='\n\n'.join(pages)
    return result


def refs_for(item):
    return [s['ref'] for s in item['sources']]


def receipt(consumer,refs,note):
    import compost
    if consumer not in CONSUMERS or not isinstance(note,str) or not note.strip() or len(note)>2000:
        raise ValueError('Name a consumer and give a discovery of 1–2,000 characters.')
    if compost.SUSPECT.search(note):
        raise ValueError('Possible secret in discovery.')
    if not isinstance(refs,list) or not 1<=len(refs)<=8:
        raise ValueError('Supply 1–8 original citations.')
    keys=set()
    for ref in refs:
        if not isinstance(ref,dict) or set(ref)!={'card','locator'} or not all(
            isinstance(v,str) and re.fullmatch('[a-f0-9]{64}',v) for v in ref.values()):
            raise ValueError('Expected original card and locator hashes.')
        keys.add((ref['card'],ref['locator']))
    return dict(schema='static.discovery/1',consumer=consumer,note=note.strip(),
                refs=[dict(card=c,locator=o) for c,o in sorted(keys)])


def resolve(db,ref):
    matches=db.execute("""SELECT h.rowid occ,c.id,c.hash,t.origin,t.member,t.idx,t.token,t.cid,
           h.node,h.start,h.end FROM card c JOIN hit h ON h.card=c.id
           JOIN thread t ON t.id=h.t JOIN source s ON t.s=s.id
           WHERE c.hash=? AND c.flag=0 AND s.complete=1""",(ref['card'],))
    for r in matches:
        if root_ref(r['hash'],r)==ref:
            return dict(id=r['id'],occurrence=r['occ'])
    return None


def record(db,request,*,commit=True):
    if (not isinstance(request,dict) or set(request)!={'schema','consumer','refs','note'}
            or request['schema']!='static.discovery/1'):
        raise ValueError('Invalid discovery. Only original citations can be returned.')
    data=receipt(request['consumer'],request['refs'],request['note'])
    key=pollen.fingerprint(data)
    for ref in data['refs']:
        if resolve(db,ref) is None:
            raise ValueError('A citation does not resolve in this store. Nothing recorded.')
    with (db if commit else nullcontext()):
        created=db.execute('INSERT OR IGNORE INTO discoveries(id,consumer,note) VALUES(?,?,?)',
                           (key,data['consumer'],data['note'])).rowcount
        db.executemany('INSERT OR IGNORE INTO discovery_sources VALUES(?,?,?)',
                       [(key,r['card'],r['locator']) for r in data['refs']])
    return dict(id=key,created=bool(created),status='derived',evidence=False)


def returns(db,occ=None,limit=25):
    if type(limit)!=int or not 1<=limit<=100:
        raise ValueError('Invalid limit.')
    args=[]
    where=''
    if occ is not None:
        ref=snapshot(db,occ)
        where='WHERE id IN (SELECT discovery FROM discovery_sources WHERE card_hash=? AND locator=?)'
        args=[ref['card'],ref['locator']]
    rows=db.execute('SELECT * FROM discoveries '+where+' ORDER BY rowid DESC LIMIT ?',(*args,limit))
    out=[]
    for row in rows:
        refs=[dict(card=r[0],locator=r[1]) for r in db.execute(
            'SELECT card_hash,locator FROM discovery_sources WHERE discovery=? ORDER BY card_hash,locator',
            (row['id'],))]
        links=[link for ref in refs if (link:=resolve(db,ref))]
        out.append(dict(row,refs=refs,links=links,status='derived',evidence=False))
    return out
