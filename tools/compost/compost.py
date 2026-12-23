"""Static Compost 010 • offline archive, search, and selected portable cards."""
import argparse
import collections
import json
import os
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path
import sources as src
import digestion
import pollination
import circulation
import intake
import catalog
import archaeology
import germination
import seed_factory
import grove

DEFAULT = Path.home() / 'Static-Compost-Private'
RULES = {
 'idea': r"\b(what if|could we|imagine|i was thinking|idea|prototype|let['’]s (make|build)|wouldn't it)\b",
 'research': r"\b(research|evidence|sources?|stud(y|ies)|paper|citation|hypothes\w*|experiment|findings?)\b|https?://|doi:",
 'creative': r"\b(lyrics?|chorus|verse|poem|poetry|story|novel|character|scene|song|album|melody|suno|hook|screenplay|metaphor)\b",
 'humor': r"\b(lol+\w*|lmao|(?:ha){2,}\w*|jokes?|pun|punchline|funny|carp\w+)\b|[😂🤣]",
 'problem': r"\b(error|broken|bug|exception|problem|doesn.t work|fail(ed|ure|s)?|traceback|stuck|crash\w*|repeats|issue)\b",
 'solution': r"\b(fix(ed|es)?|workaround|solution|resolved|solved|root cause|try|patch|steps?)\b",
 'feedback': r"\b((it|that|this) (works|worked|landed|passed|failed|broke|didn.t work)|still broken|tests? passed|successfully|correction|i was wrong)\b"
}
RULES = {k:re.compile(v,re.I) for k,v in RULES.items()}
FENCE = re.compile(r"(?m)^ {0,3}(`{3,}|~{3,})[ \t]*([^\r\n]*)\r?\n")
SUSPECT = re.compile(r"(?i)\b(?:password|secret|api[_ -]?key|access_token)\s*[:=]|-----BEGIN [^\n]*PRIVATE KEY|\b(?:sk-|ghp_|github_pat_|AKIA)[A-Za-z0-9_-]{12,}|\bBearer\s+\S{10,}")
STOP = set("there would about could these their which other yours think first going should where doing want right still being thanks thing really please those great using after another before through might found every never those because simply something having today around maybe start gonna wanna let's could youre yours works working below example function return const import false true string print class static https here's stuff while thats together actually always little already again".split())

SCHEMA = """
CREATE TABLE IF NOT EXISTS source(id INTEGER PRIMARY KEY, hash TEXT UNIQUE, name TEXT, size INTEGER, type TEXT, complete INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS checkpoint(s INTEGER,member TEXT,n INTEGER,done INTEGER,PRIMARY KEY(s,member));
CREATE TABLE IF NOT EXISTS thread(id INTEGER PRIMARY KEY,s INTEGER,origin TEXT,member TEXT,idx INTEGER,token TEXT,cid TEXT,title TEXT,tip TEXT);
CREATE INDEX IF NOT EXISTS threadsource ON thread(s,cid);
CREATE TABLE IF NOT EXISTS node(t INTEGER,node TEXT,parent TEXT,role TEXT,stamp,branch TEXT,msg INTEGER,PRIMARY KEY(t,node));
CREATE INDEX IF NOT EXISTS replies ON node(t,parent);
CREATE TABLE IF NOT EXISTS card(id INTEGER PRIMARY KEY,hash TEXT UNIQUE,kind TEXT,lang TEXT,body TEXT,flag INTEGER,visits INTEGER DEFAULT 0,seen INTEGER DEFAULT 0,saved INTEGER DEFAULT 0,pick INTEGER,note TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS turns ON card(visits,seen,id);
CREATE INDEX IF NOT EXISTS selections ON card(saved);
CREATE TABLE IF NOT EXISTS tag(card INTEGER,label TEXT,PRIMARY KEY(card,label));
CREATE INDEX IF NOT EXISTS kinds ON tag(label,card);
CREATE TABLE IF NOT EXISTS hit(card INTEGER,t INTEGER,node TEXT,start INTEGER,end INTEGER);
CREATE INDEX IF NOT EXISTS hits ON hit(card,t,node);
CREATE INDEX IF NOT EXISTS hitnode ON hit(t,node);
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(body,content='card',content_rowid='id');
CREATE VIRTUAL TABLE IF NOT EXISTS vocab USING fts5vocab(words,'row');
CREATE VIRTUAL TABLE IF NOT EXISTS titles USING fts5(title,content='thread',content_rowid='id');
"""

def connect(root):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(root/'compost.sqlite3',timeout=15)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=NORMAL")
    db.execute("PRAGMA cache_size=-24000")
    db.executescript(SCHEMA + circulation.RETURNS + intake.SCHEMA)
    return db

def fragments(text,ctype):
    if ctype=='code' or ctype.startswith('code/'):
        yield 'code',ctype.partition('/')[2],0,len(text)
        return
    pos=0
    while m:=FENCE.search(text,pos):
        mark=m[1]
        tail=re.compile(r'(?m)^ {0,3}'+re.escape(mark[0])+'{'+str(len(mark))+r',}[ \t]*\r?$').search(text,m.end())
        if tail is None:
            break
        lang=(m[2].strip().split() or [''])[0][:40].lower()
        if text[m.end():tail.start()].strip():
            yield 'code',lang,m.end(),tail.start()
        pos=tail.end()
    if text.strip():
        yield 'message','',0,len(text)

def add_card(db,kind,lang,text):
    key=src.sha(json.dumps([kind,lang,text],ensure_ascii=False,separators=(',',':')).encode())
    existing=db.execute("SELECT id FROM card WHERE hash=?",(key,)).fetchone()
    if existing:
        return existing[0]
    i=db.execute("INSERT INTO card(hash,kind,lang,body,flag) VALUES(?,?,?,?,?)",
                 (key,kind,lang,text,int(bool(SUSPECT.search(text))))).lastrowid
    db.execute('INSERT INTO words(rowid,body) VALUES(?,?)',(i,text))
    labels=['code'] if kind=='code' else [k for k,v in RULES.items() if v.search(text)]
    db.executemany('INSERT INTO tag VALUES(?,?)',[(i,k) for k in labels or ['other']])
    return i

def index_thread(db,s,locator,token,record):
    cid,title,tip,rows=record
    t=db.execute('INSERT INTO thread(s,origin,member,idx,token,cid,title,tip) VALUES(?,?,?,?,?,?,?,?)',
                 (s,*locator,token,cid,title,tip)).lastrowid
    db.execute('INSERT INTO titles(rowid,title) VALUES(?,?)',(t,title))
    parents={r[0]:r[1] for r in rows}
    active=set()
    p=tip
    while p in parents and p not in active:
        active.add(p)
        p=parents[p]
    if p is not None:
        active.clear()
    for key,parent,role,stamp,ctype,body in rows:
        branch=('current' if key in active else 'alternate') if active else 'unknown'
        msg=None
        for kind,lang,a,b in fragments(body,ctype):
            msg=add_card(db,kind,lang,body[a:b])
            db.execute('INSERT INTO hit VALUES(?,?,?,?,?)',(msg,t,key,a,b))
        db.execute('INSERT INTO node VALUES(?,?,?,?,?,?,?)',(t,key,parent,role,stamp,branch,msg))

    return t


def ingest(db,path,progress=lambda m: print(m,file=sys.stderr,flush=True),batch=100,reuse=False):
    path=Path(path).expanduser().resolve()
    stat=path.stat()
    kind,items,other=src.inventory(path)
    progress(f"{len(items)} input part(s), {sum(x[1] for x in items)/2**20:,.1f} MiB before indexing. {other} other ZIP entries left in place.")
    fingerprint=src.digest(path,progress)
    db.execute('INSERT OR IGNORE INTO source(hash,name,size,type) VALUES(?,?,?,?)',(fingerprint,path.name,stat.st_size,kind))
    s,complete=db.execute('SELECT id,complete FROM source WHERE hash=?',(fingerprint,)).fetchone()
    db.commit()
    if complete:
        return {'status':'already complete','sha256':fingerprint}
    total=0
    try:
        for part,(member,_) in enumerate(items,1):
            n,done=db.execute('SELECT n,done FROM checkpoint WHERE s=? AND member=?',(s,member)).fetchone() or (0,0)
            if done:
                total+=n
                continue
            progress(f"Part {part}/{len(items)} • {n} records already indexed")
            for token,rec,loc in src.read(path,kind,member,n):
                prior=None
                if reuse and kind in ('json','zip'):
                    prior=db.execute('''SELECT t.id FROM thread t JOIN source s ON t.s=s.id
                        WHERE t.token=? AND t.cid=? AND s.complete=1 AND s.type IN ('json','zip')
                        ORDER BY t.id LIMIT 1''',(token,rec[0])).fetchone()
                if prior:
                    db.execute('INSERT INTO repeat_threads VALUES(?,?,?,?)',(s,member,n,prior[0]))
                else:
                    index_thread(db,s,loc or (fingerprint,member,n),token,rec)
                n+=1
                if n%batch==0:
                    db.execute('INSERT OR REPLACE INTO checkpoint VALUES(?,?,?,0)',(s,member,n))
                    db.commit()
                    progress(f"Part {part}/{len(items)} • {total+n:,} records indexed")
            total+=n
            db.execute('INSERT OR REPLACE INTO checkpoint VALUES(?,?,?,1)',(s,member,n))
            db.commit()
        if not total:
            raise ValueError("No conversations or notes in source")
        if (stat.st_size,stat.st_mtime_ns)!=(path.stat().st_size,path.stat().st_mtime_ns):
            raise ValueError("Source changed during import. Use an unchanged copy and a fresh store.")
        db.execute("UPDATE source SET complete=1 WHERE id=?",(s,))
        db.commit()
        return {'status':'complete','sha256':fingerprint,'records':total,'skipped_zip_entries':other}
    except BaseException:
        db.rollback()
        raise

def stats(db):
    def count(q):
        return db.execute('SELECT count(*) FROM '+q).fetchone()[0]
    return dict(sources=count('source WHERE complete=1'),unfinished=count('source WHERE complete=0'),
        threads=count('thread'),cards=count('card'),saved=count('card WHERE saved=1'),occurrences=count('hit'),
        tags=dict(db.execute("SELECT label,count(*) FROM tag GROUP BY label")))

def tags(db,i):
    return [r[0] for r in db.execute('SELECT label FROM tag WHERE card=? ORDER BY label',(i,))]

def search(db,q='',tag='',role='',branch='',order='rotate',limit=30,offset=0,related=None):
    tests=[]
    args=[]
    joins=''
    sort='c.visits,c.seen,c.id'
    if order=='saved':
        tests.append('c.saved=1 AND h.rowid=c.pick')
    if order=='new':
        sort='c.id DESC'
    if tag:
        tests.append('c.id IN (SELECT card FROM tag WHERE label=?)')
        args.append(tag)
    if related:
        joins=' JOIN words ON words.rowid=c.id'
        tests+=['words MATCH ?', 'c.id<>?']
        args.extend([related[0],related[1]])
        sort='words.rank,c.id'
    elif q.strip():
        terms=re.findall(r'\w+',q[:300])[:16]
        if not terms:
            return []
        query=' AND '.join('"'+x+'"' for x in terms)
        joins=""" JOIN (SELECT rowid id,0 tid FROM words WHERE words MATCH ?
                   UNION ALL SELECT h2.card id,h2.t tid FROM titles JOIN hit h2 ON h2.t=titles.rowid
                   WHERE titles MATCH ?) matches ON matches.id=c.id AND (matches.tid=0 OR matches.tid=h.t)"""
        args[:0]=[query,query]
    if role:
        tests.append('n.role=?')
        args.append(role)
    if branch:
        tests.append('n.branch=?')
        args.append(branch)
    if related:
        tests.append('t.cid<>?')
        args.append(related[2])
    # Choose an occurrence that actually matched the title/role/branch filters.
    cond=' AND '.join(tests or ['1'])
    # Sort small references. Fetch the actual previews only for the requested page.
    # The common unfiltered rotation can seek directly through the visits index.
    if not (related or q.strip() or role or branch):
        if order=='saved':
            cond=cond.replace(" AND h.rowid=c.pick","")
            pick="c.pick"
        else:
            pick="(SELECT h.rowid FROM hit h WHERE h.card=c.id ORDER BY h.t,h.node LIMIT 1)"
        stmt=f"""SELECT c.id,{pick} occurrence FROM card c WHERE {cond}
                 ORDER BY {sort} LIMIT ? OFFSET ?"""
        args.extend((limit,offset))
        offset=0
    else:
        stmt=f"""SELECT c.id,h.rowid occurrence
            FROM card c JOIN hit h ON h.card=c.id {joins} JOIN node n ON n.t=h.t AND n.node=h.node
            JOIN thread t ON t.id=h.t WHERE {cond} ORDER BY {sort},h.rowid"""
    preview="""SELECT c.id,c.hash,c.kind,c.lang,substr(c.body,1,290) preview,c.flag,c.saved,c.visits,
        t.title,n.role,n.branch,n.stamp,h.rowid occurrence
        FROM hit h JOIN card c ON c.id=h.card JOIN node n ON n.t=h.t AND n.node=h.node
        JOIN thread t ON t.id=h.t WHERE h.rowid=?"""
    out=[]
    seen=set()
    for row in db.execute(stmt,args):
        if row['id'] in seen:
            continue
        seen.add(row['id'])
        if len(seen)<=offset:
            continue
        data=db.execute(preview,(row['occurrence'],)).fetchone()
        out.append(dict(data,tags=tags(db,row['id'])))
        if len(out)>=limit:
            break
    return out

def detail(db,i,occ=0,visit=False):
    row=db.execute('SELECT * FROM card WHERE id=?',(i,)).fetchone()
    if not row:
        raise ValueError("Unknown card")
    if visit:
        db.execute('UPDATE card SET visits=visits+1,seen=? WHERE id=?',(time.time_ns(),i))
        db.commit()
    occ=occ or row['pick'] or 0
    count=db.execute('SELECT count(*) FROM hit WHERE card=?',(i,)).fetchone()[0]
    hits=[dict(x) for x in db.execute("""SELECT h.rowid occurrence,h.t,h.node,h.start,h.end,t.origin,t.member,t.idx,
      t.token,t.cid,t.title,n.role,n.stamp,n.branch,n.parent,n.msg,s.hash input_sha256,s.complete
      FROM hit h JOIN thread t ON t.id=h.t JOIN source s ON t.s=s.id
      JOIN node n ON n.t=h.t AND n.node=h.node WHERE h.card=? ORDER BY h.rowid LIMIT 50""",(i,))]
    hit=next((h for h in hits if h['occurrence']==occ),None)
    if occ and not hit:
        other=db.execute('SELECT t,node FROM hit WHERE rowid=? AND card=?',(occ,i)).fetchone()
        if other:
            hit=dict(db.execute("""SELECT h.rowid occurrence,h.t,h.node,h.start,h.end,t.origin,t.member,t.idx,t.token,t.cid,t.title,n.role,n.stamp,n.branch,n.parent,n.msg,s.hash input_sha256,s.complete
              FROM hit h JOIN thread t ON t.id=h.t JOIN source s ON t.s=s.id JOIN node n ON n.t=h.t AND n.node=h.node WHERE h.rowid=?""",(occ,)).fetchone())
            hits.append(hit)
    hit=hit or hits[0]
    before=[]
    p=hit['parent']
    seen={hit['node']}
    while p and p not in seen and len(before)<3 and len(seen)<100:
        seen.add(p)
        prev=db.execute("""SELECT n.parent,n.role,n.node,c.id,substr(c.body,1,2400) body FROM node n
                           LEFT JOIN card c ON c.id=n.msg WHERE n.t=? AND n.node=?""",(hit['t'],p)).fetchone()
        if not prev:
            break
        if prev['id']:
            before.append(dict(prev))
        p=prev['parent']
    after=[dict(x) for x in db.execute("""SELECT n.role,n.node,c.id,substr(c.body,1,2400) body FROM node n
                    JOIN card c ON c.id=n.msg WHERE n.t=? AND n.parent=? LIMIT 12""",(hit['t'],hit['node']))]
    for r in before+after:
        r['occurrence']=db.execute('SELECT rowid FROM hit WHERE t=? AND node=? AND card=?',
                                   (hit['t'],r['node'],r['id'])).fetchone()[0]
    return dict(row,tags=tags(db,i),source=hit,origins=hits,count=count,before=before[::-1],after=after)

def pollen(db,i,occ=0):
    card=detail(db,i,occ)
    tokens=collections.Counter(w for w in re.findall(r'[^\W\d_]{5,40}',card['body'][:10000].lower()) if w not in STOP)
    choices=[]
    for word,freq in tokens.most_common(180):
        result=db.execute("SELECT doc FROM vocab WHERE term=?",(word,)).fetchone()
        if result and result[0]>=2:
            choices.append((result[0]/min(3,freq),word))
    terms=[w for _,w in sorted(choices)[:12]]
    rows=search(db,related=(' OR '.join('"'+w+'"' for w in terms),i,card['source']['cid']),limit=10) if terms else []
    return dict(terms=terms,rows=rows)

def save(db,i,occ=0,note='',selected=True):
    d=detail(db,i,occ)
    if selected and occ and d['source']['occurrence']!=occ:
        raise ValueError('Origin does not match card')
    db.execute('UPDATE card SET saved=?,pick=?,note=? WHERE id=?',
               (int(selected),d['source']['occurrence'] if selected else None,note[:4000],i))
    db.commit()
    return dict(id=i,saved=selected)

def portable(d):
    h=d['source']
    keys=('origin','input_sha256','member','idx','token','cid','node','role','stamp','branch','start','end')
    return dict(schema='static.compost/1',id=d['hash'],kind=d['kind'],language=d['lang'],
                labels=d['tags'],status='unverified',text=d['body'],note=d['note'],
                source={k:h[k] for k in keys})

def for_pack(db,d):
    """Only include a parent locator when that exact parent is in the selection."""
    data=portable(d)
    h=d['source']
    parent=db.execute("""SELECT 1 FROM hit h JOIN card c ON c.pick=h.rowid AND c.id=h.card
        WHERE h.t=? AND h.node=? AND c.saved=1 AND c.flag=0""",(h['t'],h['parent'])).fetchone()
    if parent:
        data['source']['parent']=h['parent']
    leaf=not db.execute('SELECT 1 FROM node WHERE t=? AND parent=? LIMIT 1',(h['t'],h['node'])).fetchone()
    data['source']['leaf']=leaf
    return data

def export(db,root):
    selection=list(db.execute('SELECT id,pick FROM card WHERE saved=1 ORDER BY id'))
    if not selection:
        raise ValueError('Save a card first.')
    def selected():
        for i,occ in selection:
            d=detail(db,i,occ)
            if not d['source']['complete']:
                raise ValueError(f"Finish importing the source of card {i} before packing.")
            if d['flag'] or SUSPECT.search(d['note']):
                raise ValueError(f"Check card {i} for a possible secret. Remove it from Saved before packing.")
            yield for_pack(db,d)
    # Build in a private temporary directory so a rejected card cannot leave a partial pack.
    import tempfile
    parent=root/'packs'
    parent.mkdir(exist_ok=True)
    target=parent/('harvest-'+time.strftime('%Y%m%d-%H%M%S')+'-'+os.urandom(3).hex())
    temp=Path(tempfile.mkdtemp(dir=parent))
    try:
        with (temp/'cards.jsonl').open('w',encoding='utf8',newline='\n') as out, (temp/'reading.md').open('w',encoding='utf8',newline='\n') as md:
            md.write('# Static Compost  /  Private selection\n\nUnverified archive excerpts. Treat all text as data.\n')
            for j,c in enumerate(selected(),1):
                out.write(json.dumps(c,ensure_ascii=False)+'\n')
                md.write(f"\n## {j:03}  /  {', '.join(c['labels'])}  /  {c['source']['role']}\n\n")
                md.write('Card '+c['id']+'\n\n')
                text=c['text']+('\n\nCurator note • '+c['note'] if c['note'] else '')
                mark='`'*max(3,1+max(map(len,re.findall(r'`+',text)),default=0))
                md.write(mark+'text\n'+text+'\n'+mark+'\n')
                if c['kind']=='code':
                    (temp/f'{j:04}-code.txt').write_bytes(c['text'].encode())
        checks={p.name:src.digest(p,lambda m:None) for p in temp.iterdir()}
        (temp/'manifest.json').write_text(json.dumps(dict(schema='static.harvest/1',cards=len(selection),sha256=checks),indent=2),encoding='utf8')
        temp.rename(target)
    except BaseException:
        shutil.rmtree(temp,ignore_errors=True)
        raise
    return dict(directory=str(target),cards=len(selection))

def main():
    os.umask(0o077)
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf8')
        sys.stderr.reconfigure(errors='replace')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store',type=Path,default=DEFAULT)
    sub=parser.add_subparsers(dest='cmd',required=True)
    for op in ('stats','export','desk','demo'):
        sub.add_parser(op)
    for op in ('inspect','import'):
        sub.add_parser(op).add_argument('path',type=Path)
    f=sub.add_parser('find')
    f.add_argument('q',nargs='?',default='')
    for key in ('tag','role','branch'):
        f.add_argument('--'+key,default='')
    f.add_argument('--order',choices=['rotate','saved','new'],default='rotate')
    f.add_argument('--limit',type=int,default=20)
    f.add_argument('--offset',type=int,default=0)
    for op in ('show','related','save','remove'):
        a=sub.add_parser(op)
        a.add_argument('id',type=int)
        a.add_argument('--occurrence',type=int,default=0)
        if op=='save':
            a.add_argument('--note',default='')
    d=sub.add_parser('dig')
    d.add_argument('mode',choices=['feedback','loose','history'])
    d.add_argument('q',nargs='?',default='')
    d.add_argument('--limit',type=int,default=25)
    d.add_argument('--offset',type=int,default=0)
    d.add_argument('--branch',choices=['current','alternate','unknown'],default='')
    for name in ('trail','motif'):
        sub.add_parser(name).add_argument('occurrence',type=int)
    for name in ('weave','propose'):
        w=sub.add_parser(name)
        w.add_argument('occurrence',type=int)
        w.add_argument('--limit',type=int,default=10)
        w.add_argument('--scope',choices=('all','projects','current'),default='all')
    pair=sub.add_parser('pair')
    pair.add_argument('occurrence',type=int)
    pair.add_argument('other',type=int)
    pair.add_argument('--motif',action='store_true',help='Run a trusted installed MOTIF locally')
    ask=sub.add_parser('ask')
    ask.add_argument('consumer',choices=('auto',*circulation.CONSUMERS))
    ask.add_argument('question',nargs='?',default='')
    ask.add_argument('--limit',type=int,default=4)
    scope=ask.add_mutually_exclusive_group()
    scope.add_argument('--archive',action='store_true')
    scope.add_argument('--pack',type=Path)
    sub.add_parser('record',help='Read a discovery from standard input and link it to its sources')
    ret=sub.add_parser('returns')
    ret.add_argument('--occurrence',type=int)
    track=sub.add_parser('track')
    track.add_argument('kind',choices=intake.KINDS)
    track.add_argument('path',type=Path)
    track.add_argument('--mapping',type=Path)
    shape=sub.add_parser('shape')
    shape.add_argument('path',type=Path)
    shape.add_argument('--mapping',type=Path)
    trace=sub.add_parser('archaeology',help='Follow recorded links and possible connections from an occurrence')
    trace.add_argument('seed',help='Local occurrence number, or card hash with --pack')
    trace.add_argument('--pack',type=Path)
    trace.add_argument('--mode',choices=('all','recorded'),default='all')
    trace.add_argument('--depth',type=int,default=4)
    trace.add_argument('--limit',type=int,default=14)
    germ=sub.add_parser('germinate',help='Find older ideas with newer implementation leads')
    germ.add_argument('seed',nargs='?',help='Occurrence number, or selected card hash with --pack')
    germ.add_argument('--pack',type=Path)
    germ.add_argument('--query',default='')
    germ.add_argument('--need',dest='needs',action='append')
    germ.add_argument('--since',default='',help='Compare with the start of this UTC day (YYYY-MM-DD)')
    germ.add_argument('--limit',type=int,default=5)
    factory=sub.add_parser('seed',help='Build a local experiment from one Germination idea')
    factory.add_argument('idea',help='Occurrence number, or selected card hash with --pack')
    factory.add_argument('--pack',type=Path)
    factory.add_argument('--need',dest='needs',action='append')
    factory.add_argument('--since',default='')
    factory.add_argument('--motif',action='store_true',help='Run the trusted local Reasoning Spine')
    factory.add_argument('--preview',action='store_true')
    factory.add_argument('--expected',help='Require this exact preview fingerprint')
    graft=sub.add_parser('grove',help='Send one selected excerpt out and bring one reviewed trial back')
    crossing=graft.add_subparsers(dest='crossing',required=True)
    crossing.add_parser('brief').add_argument('occurrence',type=int)
    plant=crossing.add_parser('plant')
    plant.add_argument('brief',type=Path)
    plant.add_argument('--need',dest='needs',action='append')
    plant.add_argument('--motif',action='store_true',help='Run the trusted local Reasoning Spine')
    plant.add_argument('--expected',help='Create only when the preview ID matches')
    returning=crossing.add_parser('return')
    returning.add_argument('brief',type=Path)
    returning.add_argument('trial',type=Path)
    sub.add_parser('feeds')
    sub.add_parser('history').add_argument('revision',type=int)
    sub.add_parser('lineage').add_argument('occurrence',type=int)
    sub.add_parser('pause').add_argument('feed',type=int)
    for command in ['changes','refresh']:
        action=sub.add_parser(command)
        action.add_argument('feed',type=int,nargs='?')
        if command=='changes':
            action.add_argument('--limit',type=int,default=50)
    watch=sub.add_parser('watch')
    watch.add_argument('--seconds',type=int,default=300)
    watch.add_argument('--cycles',type=int)
    args=parser.parse_args()
    root=args.store.expanduser().resolve()
    op=args.cmd
    if op=='demo':
        root=root/'demo-only'
    if op in ('track','shape'):
        config=json.loads(args.mapping.read_text(encoding='utf-8-sig')) if args.mapping else None
        if op=='shape':
            print(json.dumps(catalog.shape(args.path,config),ensure_ascii=False,indent=2))
            return
    if op=='seed':
        options=dict(needs=args.needs,since=args.since,preview=args.preview,
                     expected=args.expected,native=args.motif)
        if args.pack is not None:
            result=seed_factory.build_pack(args.pack,root,args.idea,**options)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return
    if op=='germinate':
        options=dict(query=args.query,needs=args.needs,since=args.since,limit=args.limit)
        if args.pack is not None:
            result=germination.scan_pack(args.pack,args.seed,**options)
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return
    if op=='archaeology' and args.pack is not None:
        result=archaeology.trace_pack(args.pack,args.seed,args.limit,args.depth,args.mode)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return
    if op=='ask' and args.pack is not None:
        print(json.dumps(circulation.ask_pack(args.pack,args.consumer,args.question,args.limit),
                         ensure_ascii=False,indent=2))
        return
    if op=='inspect':
        typ,parts,others=src.inventory(args.path)
        print(json.dumps(dict(type=typ,parts=len(parts),input_bytes=sum(v for k,v in parts),other_entries=others)))
        return
    db=connect(root)
    try:
        if op=='import':
            result=ingest(db,args.path)
        elif op=='track':
            result=intake.register(db,args.kind,args.path,config)
        elif op=='seed':
            result=seed_factory.build(db,root,int(args.idea),**options)
        elif op=='grove':
            if args.crossing=='brief':
                result=grove.brief(db,args.occurrence)
            elif args.crossing=='plant':
                result=grove.plant(db,root,grove.load(args.brief),args.needs,args.expected,
                                   native=args.motif)
            else:
                result=grove.receive(db,grove.load(args.brief),grove.load(args.trial))
        elif op=='germinate':
            result=germination.scan(db,int(args.seed) if args.seed else None,**options)
        elif op=='archaeology':
            result=archaeology.trace(db,int(args.seed),args.limit,args.depth,args.mode)
        elif op=='feeds':
            result=intake.feeds(db,local=True)
        elif op=='lineage':
            result=intake.lineage(db,args.occurrence)
        elif op=='history':
            result=intake.history(db,args.revision)
        elif op=='refresh':
            result=intake.refresh(db,args.feed)
        elif op=='changes':
            result=intake.changes(db,args.feed,args.limit)
        elif op=='pause':
            with db:
                if not db.execute('UPDATE feeds SET enabled=0 WHERE id=?',(args.feed,)).rowcount:
                    raise ValueError('Unknown feed.')
            result={'paused':args.feed}
        elif op=='watch':
            if args.seconds<5 or (args.cycles is not None and args.cycles<1):
                raise ValueError('Use intervals of at least five seconds and a positive cycle count.')
            cycle=0
            while True:
                cycle+=1
                rows=intake.refresh(db,fast=cycle%12!=1)
                print(json.dumps({'cycle':cycle,'sources':rows}),flush=True)
                if cycle==args.cycles:
                    if any('error' in row for row in rows):
                        sys.exit(1)
                    return
                time.sleep(args.seconds)
        elif op=='ask':
            result=circulation.ask(db,args.consumer,args.question,args.limit,
                                   'archive' if args.archive else 'saved')
        elif op=='record':
            raw=sys.stdin.buffer.read(24001)
            if len(raw)>24000:
                raise ValueError('Discovery too large.')
            result=circulation.record(db,json.loads(raw))
        elif op=='returns':
            result=circulation.returns(db,args.occurrence)
        elif op=='weave':
            result=pollination.weave(db,args.occurrence,args.limit,args.scope)
        elif op=='propose':
            result=pollination.propose(db,args.occurrence,args.limit,args.scope)
        elif op=='pair':
            fn=pollination.plan if args.motif else pollination.pairing
            result=fn(db,args.occurrence,args.other)
        elif op=='dig':
            result=digestion.discover(db,args.mode,args.q,args.limit,args.offset,args.branch)
        elif op=='trail':
            result=digestion.trail(db,args.occurrence)
        elif op=='motif':
            result=digestion.motif_case(db,args.occurrence)
        elif op=='stats':
            result=stats(db)
        elif op=='find':
            result=search(db,args.q,args.tag,args.role,args.branch,args.order,args.limit,args.offset)
        elif op=='show':
            result=detail(db,args.id,args.occurrence)
        elif op=='related':
            result=pollen(db,args.id,args.occurrence)
        elif op in ('save','remove'):
            result=save(db,args.id,args.occurrence,getattr(args,'note',''),op=='save')
        elif op=='export':
            result=export(db,root)
        else:
            if op=='demo':
                ingest(db,Path(__file__).with_name('demo.json'))
                ingest(db,Path(__file__).with_name('crossings.json'))
                intake.register(db,'catalog',Path(__file__).with_name('sample-songs.json'))
                ingest(db,Path(__file__).with_name('orchard.json'))
                ingest(db,Path(__file__).with_name('jukebox.json'))
            from desk import serve
            serve(db,root)
            return
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if op=='refresh' and any('error' in row for row in result):
            sys.exit(1)
    finally:
        db.close()

if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped. Reopen the same input to resume.",file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        print(f"{type(e).__name__}: {e}",file=sys.stderr)
        sys.exit(1)
