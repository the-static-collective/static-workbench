"""Bounded, read-only idea trails. Edges describe evidence, never causation."""
import heapq
import itertools
import json
import re

import circulation
import harvest
import intake
import pollination as pollen

# Metadata labels in song cards are poor clues. Keep the words in the values.
LABEL = re.compile(r'^(?:Lyrics|Prompt|Style) · ',re.M)
METADATA = re.compile(r'^(?:Id|Title|Album|Created|Duration|Parent|Version|Artist) · .*$',re.M)
WORD = re.compile(r'[^\W_]+',re.UNICODE)
IGNORE = pollen.COMMON | set('lyrics chorus title verse album description metadata javascript '
                             'because first second thing other those really right could should '
                             'there their these music named would about after every world'.split())
WINDOW=48
EXPAND=12


def tokens(d):
    text=d['body']
    if text.startswith('Song\nId · '):
        text=LABEL.sub('',METADATA.sub('',text.partition('\n')[2]))
    return WORD.findall(text.casefold())


def vocabulary(db,words):
    terms=[]
    for word in list(dict.fromkeys(w for w in words if 4<=len(w)<=40 and w not in IGNORE
                                   and w.isalpha()))[:160]:
        row=db.execute('SELECT doc FROM vocab WHERE term=?',(word,)).fetchone()
        if row and row[0]>1:
            terms.append((row[0],word))
    return [w for _,w in sorted(terms)[:12]]


def contrast(a,b):
    """A small, literal comparison of the two samples, independent of time order."""
    def distinct(d):
        return dict.fromkeys(w for w in tokens(d) if 4<=len(w)<=40 and w.isalpha() and w not in IGNORE)
    left,right=distinct(a),distinct(b)
    return dict(only_via=[w for w in left if w not in right][:6],
                only_here=[w for w in right if w not in left][:6])


def phrase(left,right,shared):
    """Longest matching run up to 12 tokens, containing a search term."""
    for size in range(min(12,len(left),len(right)),3,-1):
        windows={tuple(left[i:i+size]) for i in range(len(left)-size+1)}
        for i in range(len(right)-size+1):
            part=tuple(right[i:i+size])
            if part in windows and shared.intersection(part) and max(map(len,part))<=60:
                return ' '.join(part)
    return ''


def matches(db,d,read):
    # Equal hashes locate identical cards even when they are the only FTS document.
    words=tokens(d)
    if len(words)>=4 or (d['kind']=='code' and d['size']>=20):
        for occ, in db.execute("""SELECT h.rowid FROM hit h JOIN thread t ON h.t=t.id
                WHERE h.card=? AND t.cid<>? ORDER BY h.t,h.node LIMIT 8""",(d['id'],d['cid'])):
            yield 4,occ,'identical card',[]
    terms=vocabulary(db,words)
    if not terms:
        return
    query=' OR '.join('"'+t+'"' for t in terms)
    results=[]
    for card, in db.execute("""SELECT rowid FROM words WHERE words MATCH ? AND rowid<>?
                              ORDER BY rank,rowid LIMIT ?""",(query,d['id'],WINDOW)):
        rows=db.execute("""SELECT h.rowid FROM hit h JOIN thread t ON h.t=t.id
            JOIN source s ON s.id=t.s WHERE h.card=? AND t.cid<>? AND s.complete=1
            ORDER BY h.t,h.node LIMIT 2""",(card,d['cid']))
        for occ, in rows:
            other=read(occ)
            if not other:
                continue
            other_words=tokens(other)
            candidates=set(other_words)
            shared=[w for w in terms if w in candidates]
            if not shared:
                continue
            run=phrase(words,other_words,set(shared))
            if run:
                results.append((5 if len(run.split())>=6 else 7,occ,'shared phrase',[run]))
            elif len(shared)>=2:
                results.append((8,occ,'shared words',shared[:5]))
    yield from sorted(results,key=lambda r:(r[0],-len(' '.join(r[3])),r[1]))[:8]


def structure(db,d,archive,direction):
    """The first occurrence is the one nearer the chosen seed."""
    t,node=d['t'],d['node']
    for occ, in db.execute("""SELECT rowid FROM hit WHERE t=? AND node=? AND rowid<>?
                              ORDER BY rowid LIMIT 8""",(t,node,d['occurrence'])):
        yield occ,'same message',direction
    # Do not walk up to a question and back down into a sibling answer.
    message=db.execute('SELECT msg FROM node WHERE t=? AND node=?',(t,node)).fetchone()[0]
    if d['id']!=message:
        return
    if direction!='down':
        for occ, in db.execute("""SELECT h.rowid FROM node n JOIN node p ON p.t=n.t AND p.node=n.parent
            JOIN hit h ON h.t=p.t AND h.node=p.node AND h.card=p.msg
            WHERE n.t=? AND n.node=? LIMIT 1""",(t,node)):
            yield occ,'parent message','up'
    if direction!='up':
        for occ, in db.execute("""SELECT h.rowid FROM node n JOIN hit h
            ON h.t=n.t AND h.node=n.node AND h.card=n.msg
            WHERE n.t=? AND n.parent=? ORDER BY h.rowid LIMIT 8""",(t,node)):
            yield occ,'direct reply','down'
    if not archive:
        return
    rev=db.execute('SELECT * FROM revisions WHERE thread=? ORDER BY id DESC LIMIT 1',(t,)).fetchone()
    if not rev:
        return
    def first(thread):
        return db.execute("""SELECT h.rowid FROM hit h JOIN card c ON h.card=c.id
                 WHERE h.t=? ORDER BY (c.kind='message') DESC,h.rowid LIMIT 1""",(thread,)).fetchone()
    feed,item=rev['feed'],rev['item']
    # Fixed operators and sort orders. Ordering is scan history, not authorship.
    for op,order,reason in [('<','DESC','earlier scan'),('>','ASC','later scan')]:
        neighbor=db.execute(f"""SELECT thread FROM revisions WHERE feed=? AND item=? AND id {op} ?
               AND thread IS NOT NULL AND thread<>? ORDER BY id {order} LIMIT 1""",
               (feed,item,rev['id'],t)).fetchone()
        if neighbor and (hit:=first(neighbor[0])):
            yield hit[0],reason,''
    if d['source']=='catalog':
        for link in intake.lineage(db,d['occurrence'])['related'][:12]:
            yield link['occurrence'],'catalog '+link['relation'],''
    if d['source']=='git':
        detail=json.loads(rev['detail'])
        commits=detail.get('parents',[]) if item.startswith('commit:') else [detail['commit']]
        for commit in commits[:8]:
            row=db.execute("""SELECT r.thread FROM latest l JOIN revisions r ON r.id=l.revision
                  WHERE l.feed=? AND l.item=?""",(feed,'commit:'+commit)).fetchone()
            if row and (hit:=first(row[0])):
                yield hit[0],('parent commit' if item.startswith('commit:') else 'observed at commit'),''


def describe(d):
    typ=d['source']
    if typ=='git':
        return ('Git commit','commit time') if d['member'].startswith('commit:') else ('Git file','')
    if typ=='documents':
        return ('Code' if d['kind']=='code' else 'Document','file modified')
    if typ=='catalog':
        return 'Song','catalog date'
    if typ=='notes':
        return 'Note','note time'
    if not typ:
        return ('Selected code' if d['kind']=='code' else 'Selection'),'source time'
    return ('Code block' if d['kind']=='code' else 'Conversation'),'message time'


def trace(db,occ,limit=14,depth=4,mode='all'):
    return _walk(db,occ,limit,depth,mode,'archive')


def trace_pack(folder,card,limit=14,depth=4,mode='all'):
    with circulation.projection(harvest.cards(folder)) as db:
        row=db.execute('SELECT h.rowid FROM hit h JOIN card c ON c.id=h.card WHERE c.hash=?',(card,)).fetchone()
        if not row:
            raise ValueError('Choose a card hash from this pack.')
        return _walk(db,row[0],limit,depth,mode,'pack')


def _walk(db,occ,limit,depth,mode,scope):
    if (type(occ)!=int or type(limit)!=int or type(depth)!=int or not 1<=limit<=24
            or not 1<=depth<=5 or mode not in ('all','recorded')):
        raise ValueError('Choose an occurrence, 1–24 entries, 1–5 steps and all or recorded.')
    cache={}
    def read(number):
        if number not in cache:
            try:
                d=pollen.get(db,number)
            except ValueError:
                cache[number]=None
                return None
            d['source'],d['member']=db.execute("""SELECT s.type,t.member FROM thread t
                    JOIN source s ON s.id=t.s WHERE t.id=?""",(d['t'],)).fetchone()
            cache[number]=None if d['flag'] else d
        return cache[number]

    if not read(occ):
        raise ValueError('Choose an unflagged occurrence from a completed source.')
    serial=itertools.count()
    queue=[(0,next(serial),occ,0,None,0,'')]
    visited=set()
    repeats={}
    local=[]
    trail=[]
    expanded=0
    while queue and len(trail)<limit:
        cost,_,num,hops,via,guesses,direction=heapq.heappop(queue)
        d=read(num)
        if not d:
            continue
        key=(d['cid'],d['node'],d['hash'])
        if key in visited:
            continue
        signature=(describe(d)[0],d['normalized'])
        if via and via['evidence']=='match' and repeats.get(signature,0)>=2:
            continue
        repeats[signature]=repeats.get(signature,0)+1
        visited.add(key)
        if via:
            via.update(contrast(local[via['step']-1],d))
        local.append(d)
        slot=len(trail)+1
        medium,basis=describe(d)
        entry=circulation.cite(db,d,scope)
        entry.update(step=slot,medium=medium,date_basis=basis if d['stamp'] else None,
                     via=via,hops=hops,possible=bool(guesses))
        trail.append((d['stamp'],entry))
        if hops>=depth or expanded>=EXPAND or slot==limit:
            continue
        expanded+=1
        def push(weight,other,relation,proof,way):
            speculative=weight>1
            edge=dict(step=slot,relation=relation,clues=proof,
                      evidence='match' if speculative else 'recorded')
            heapq.heappush(queue,(cost+weight,next(serial),other,hops+1,edge,
                                  guesses+int(speculative),way))
        for other,relation,way in structure(db,d,scope=='archive',direction):
            push(1,other,relation,[],way)
        if mode=='all' and guesses<2:
            for weight,other,relation,clues in matches(db,d,read):
                if guesses and relation=='shared words':
                    continue
                push(weight,other,relation,clues,'')
    ordered=sorted(trail,key=lambda pair:(pair[0] is None,pair[0] or 0,pair[1]['step']))
    return dict(schema='static.archaeology/1',scope=scope,mode=mode,seed=trail[0][1]['ref'],
                entries=[entry for _,entry in ordered],coverage='bounded',execution='NONE',
                caution='Dates are source metadata. Matches suggest connections. Neither establishes influence.')
