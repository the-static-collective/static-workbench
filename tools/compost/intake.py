"""User-selected local feeds, append-only changes, repeatable refresh."""
from collections import Counter
import json
import zipfile
from pathlib import Path

import catalog
import circulation
import documents
import localgit
import sources as src

KINDS=('backup','documents','git','catalog','returns')
SCHEMA="""
CREATE TABLE IF NOT EXISTS feeds(
 id INTEGER PRIMARY KEY,kind TEXT NOT NULL,path TEXT NOT NULL,config TEXT NOT NULL,
 enabled INTEGER NOT NULL DEFAULT 1,checked TEXT,summary TEXT,UNIQUE(kind,path));
CREATE TABLE IF NOT EXISTS revisions(
 id INTEGER PRIMARY KEY,feed INTEGER NOT NULL,item TEXT NOT NULL,digest TEXT,
 state TEXT NOT NULL,previous INTEGER,thread INTEGER,detail TEXT,at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS revision_history ON revisions(feed,item,id);
CREATE INDEX IF NOT EXISTS revision_thread ON revisions(thread);
CREATE TABLE IF NOT EXISTS latest(
 feed INTEGER NOT NULL,item TEXT NOT NULL,revision INTEGER NOT NULL,PRIMARY KEY(feed,item));
CREATE TABLE IF NOT EXISTS repeat_threads(
 s INTEGER,member TEXT,idx INTEGER,original INTEGER,PRIMARY KEY(s,member,idx));
CREATE INDEX IF NOT EXISTS repeated_original ON repeat_threads(original);
CREATE INDEX IF NOT EXISTS thread_tokens ON thread(token,cid);
"""


def register(db,kind,path,config=None):
    p=Path(path).expanduser()
    if kind not in KINDS or documents.linked(p):
        raise ValueError('Choose a supported source and a direct local path.')
    if kind!='catalog' and config:
        raise ValueError('Only song catalogs use a mapping.')
    name=str(p.resolve(strict=True))
    old=db.execute('SELECT * FROM feeds WHERE kind=? AND path=?',(kind,name)).fetchone()
    if old and config is None:
        config=json.loads(old['config'])
    if config is not None and not isinstance(config,dict):
        raise ValueError('Invalid mapping object.')
    encoded=json.dumps(config or {},sort_keys=True)
    # A bad first scan stays disabled. Re-register with a corrected mapping to retry.
    if not old:
        with db:
            db.execute('INSERT INTO feeds(kind,path,config,enabled) VALUES(?,?,?,0)',(kind,name,encoded))
    fid=db.execute('SELECT id FROM feeds WHERE kind=? AND path=?',(kind,name)).fetchone()[0]
    return sync(db,fid,config=encoded)


class Scan:
    def __init__(self,db,feed):
        self.db=db
        self.fid=feed['id']
        self.kind=feed['kind']
        self.path=Path(feed['path'])
        self.config=json.loads(feed['config'])
        self.counts=Counter()
        self.skips=Counter()
        self.old={r['item']:r for r in db.execute("""SELECT r.* FROM latest l
            JOIN revisions r ON l.revision=r.id WHERE l.feed=?""",(self.fid,))}
        self.seen=set()

    def same(self,key,digest):
        if key in self.seen:
            raise ValueError('Duplicate source entry. Previous snapshot kept.')
        self.seen.add(key)
        old=self.old.get(key)
        if old and old['digest']==digest:
            self.counts['unchanged']+=1
            return True
        return False

    def event(self,key,digest,t=None,detail=None):
        old=self.old.get(key)
        state=('missing' if digest is None else 'added' if not old else
               'restored' if old['digest'] is None else 'changed')
        self.counts[state]+=1
        rid=self.db.execute("""INSERT INTO revisions(feed,item,digest,state,previous,thread,detail)
             VALUES(?,?,?,?,?,?,?)""",(self.fid,key,digest,state,old['id'] if old else None,t,
                                      json.dumps(detail or {},ensure_ascii=False))).lastrowid
        self.db.execute('INSERT OR REPLACE INTO latest VALUES(?,?,?)',(self.fid,key,rid))

    def store(self,key,version,member,idx,token,origin,title,ctype,text,stamp,detail=None):
        import compost
        if not text.strip():
            self.event(key,version,detail=detail)
            self.skips['empty']+=1
            return
        if compost.SUSPECT.search(text):
            self.skips['possible_secret']+=1
            if self.kind=='git' and key.startswith('commit:'):
                self.event(key,version,detail=dict(detail,omitted='possible_secret'))
            return
        cid='feed-'+src.sha(json.dumps([self.kind,str(self.path),key]).encode())
        unique=src.sha(json.dumps([cid,version,origin]).encode())
        self.db.execute("""INSERT OR IGNORE INTO source(hash,name,size,type,complete)
                       VALUES(?,?,?,?,1)""",(unique,self.path.name,len(text.encode()),self.kind))
        s=self.db.execute('SELECT id FROM source WHERE hash=?',(unique,)).fetchone()[0]
        existing=self.db.execute('SELECT id FROM thread WHERE s=? AND cid=?',(s,cid)).fetchone()
        if existing:
            t=existing[0]
        else:
            rows=[('item',None,'note',stamp,ctype,text)]
            t=compost.index_thread(self.db,s,(origin,member,idx),token,(cid,title,'item',rows))
        self.event(key,version,t,detail)

    def document(self,key,name,raw,version,stamp=None,detail=None):
        try:
            ctype,text=documents.decode(name,raw)
        except (UnicodeError,zipfile.BadZipFile,KeyError,ValueError,documents.ElementTree.ParseError):
            self.skips['unreadable_document']+=1
            return
        digest=src.sha(raw)
        self.store(key,version,name,0,digest,digest,key,ctype,text,stamp,detail)

    def git(self):
        with localgit.LocalGit(self.path) as git:
            heads=git.heads()
            previous={k[4:]:r['digest'] for k,r in self.old.items() if k.startswith('ref:') and r['digest']}
            for oid,parents,ts in git.history(heads,previous):
                key='commit:'+oid
                if self.same(key,oid):
                    continue
                data=git.object(oid,'commit')
                text=data.partition(b'\n\n')[2].decode('utf8','replace')
                title=f'{self.path.name} · {oid[:10]} · '+text.partition('\n')[0][:120]
                digest=src.sha(data)
                self.store(key,oid,key,0,digest,digest,title,'text',text,ts,
                           dict(commit=oid,parents=parents))
            for ref,tip in heads.items():
                key='ref:'+ref
                if self.same(key,tip):
                    continue
                self.event(key,tip,detail=dict(commit=tip))
                for name,blob in git.tree(tip,self.skips):
                    item=f'file:{ref}:{name}'
                    if not self.same(item,blob):
                        self.document(item,name,git.object(blob,'blob'),blob,
                                      detail=dict(branch=ref,commit=tip,blob=blob))
            for key,row in self.old.items():
                if key.startswith('file:'):
                    ref=key.split(':',2)[1]
                    if ref in heads and previous.get(ref)==heads[ref]:
                        self.seen.add(key)
            if heads!=git.heads():
                raise ValueError('Git refs changed mid-scan. Retry refresh.')

    def catalog(self):
        for key,version,member,idx,token,digest,title,body,stamp,parent in catalog.songs(self.path,self.config):
            if not self.same(key,version):
                self.store(key,version,member,idx,token,digest,title,'text',body,stamp,
                           dict(song_id=key,member=member,row=idx,parent=parent))

    def returns(self):
        if not self.path.is_dir():
            raise ValueError('Select a dedicated discovery inbox folder.')
        for path in sorted(self.path.glob('*.return.json')):
            if documents.linked(path) or not path.is_file():
                self.skips['excluded']+=1
                continue
            with path.open('rb') as f:
                raw=f.read(24001)
            if len(raw)>24000:
                raise ValueError('Return file too large.')
            digest=src.sha(raw)
            if not self.same(path.name,digest):
                result=circulation.record(self.db,json.loads(raw),commit=False)
                self.event(path.name,digest,detail=result)

    def backups(self,fast):
        import compost
        paths=sorted(p for p in self.path.iterdir() if p.suffix.lower()=='.zip') if self.path.is_dir() else [self.path]
        for p in paths:
            if documents.linked(p) or not p.is_file():
                self.skips['excluded']+=1
                continue
            st=p.stat()
            hint=[st.st_size,st.st_mtime_ns]
            old=self.old.get(p.name)
            if fast and old and old['digest'] and json.loads(old['detail']).get('stat')==hint:
                self.same(p.name,old['digest'])
                continue
            kind,_,_=src.inventory(p)
            if kind not in ('zip','json'):
                raise ValueError('Use a ChatGPT export ZIP or conversation JSON.')
            # Preserve the existing importer checkpoints, even if a subsequent file fails.
            result=compost.ingest(self.db,p,reuse=True)
            digest=result['sha256']
            if not self.same(p.name,digest):
                n=self.db.execute("""SELECT count(*) FROM repeat_threads r
                    JOIN source s ON r.s=s.id WHERE s.hash=?""",(digest,)).fetchone()[0]
                self.counts['reused_threads']+=n
                self.counts['indexed_threads']+=max(0,result.get('records',0)-n)
                self.event(p.name,digest,detail=dict(stat=hint,source=digest,reused_threads=n))
                self.db.commit()

    def run(self,fast=False):
        p=self.path
        if documents.linked(p) or p.resolve(strict=True)!=p:
            raise ValueError('Source path changed. Select it again.')
        store=Path(self.db.execute('PRAGMA database_list').fetchone()[2]).parent.resolve()
        if p==store or store in p.parents:
            raise ValueError('Keep intake sources outside the private store.')
        before=p.stat()
        if self.kind=='backup':
            self.backups(fast)
        elif self.kind=='documents':
            for name,raw,ts in documents.files(p,store,self.skips):
                digest=src.sha(raw)
                if not self.same(name,digest):
                    self.document(name,name,raw,digest,ts)
        else:
            getattr(self,self.kind)()
        if p.is_file() and (before.st_mtime_ns,before.st_size)!=(p.stat().st_mtime_ns,p.stat().st_size):
            raise ValueError('Source changed during scan. Retry refresh.')
        for key,r in self.old.items():
            if r['digest'] is not None and key not in self.seen and not (self.kind=='git' and key.startswith('commit:')):
                self.event(key,None)
        return dict(feed=self.fid,kind=self.kind,counts=dict(self.counts),skipped=dict(self.skips))


def sync(db,fid,fast=False,config=None):
    row=db.execute('SELECT * FROM feeds WHERE id=?',(fid,)).fetchone()
    if not row:
        raise ValueError('Unknown source.')
    cfg=row['config'] if config is None else config
    with db:
        if row['kind']!='backup':
            db.execute('BEGIN IMMEDIATE')
        result=Scan(db,dict(row,config=cfg)).run(fast)
        db.execute('UPDATE feeds SET enabled=1,config=?,checked=CURRENT_TIMESTAMP,summary=? WHERE id=?',
                   (cfg,json.dumps(result),fid))
    return result


def refresh(db,fid=None,fast=False):
    ids=[fid] if fid is not None else [r[0] for r in db.execute('SELECT id FROM feeds WHERE enabled=1 ORDER BY id')]
    results=[]
    for number in ids:
        try:
            results.append(sync(db,number,fast))
        except Exception as exc:
            db.rollback()
            results.append(dict(feed=number,error=f'{type(exc).__name__}: {exc}'))
    return results


def feeds(db,local=False):
    return [dict(id=r['id'],kind=r['kind'],name=r['path'] if local else Path(r['path']).name,
                 enabled=bool(r['enabled']),checked=r['checked'],last=json.loads(r['summary'] or '{}'))
            for r in db.execute('SELECT * FROM feeds ORDER BY id')]


def changes(db,fid=None,limit=50):
    if not 1<=limit<=500:
        raise ValueError('Choose 1–500 changes.')
    where='WHERE feed=?' if fid is not None else ''
    args=(fid,limit) if fid is not None else (limit,)
    output=[]
    for r in db.execute('SELECT * FROM revisions '+where+' ORDER BY id DESC LIMIT ?',args):
        card=db.execute('SELECT card,rowid FROM hit WHERE t=? ORDER BY rowid LIMIT 1',(r['thread'],)).fetchone()
        output.append(dict(r,detail=json.loads(r['detail']),card=card[0] if card else None,
                           occurrence=card[1] if card else None))
    return output


def history(db,revision):
    """Up to 100 earlier states of one item, starting at the chosen revision."""
    output=[]
    while revision and len(output)<100:
        row=db.execute('SELECT * FROM revisions WHERE id=?',(revision,)).fetchone()
        if not row:
            raise ValueError('Unknown revision.')
        card=db.execute('SELECT card,rowid FROM hit WHERE t=? ORDER BY rowid LIMIT 1',(row['thread'],)).fetchone()
        output.append(dict(row,detail=json.loads(row['detail']),card=card[0] if card else None,
                           occurrence=card[1] if card else None))
        revision=row['previous']
    return output


def lineage(db,occ):
    source=db.execute("""SELECT t.id,t.cid,s.type FROM hit h JOIN thread t ON h.t=t.id
             JOIN source s ON s.id=t.s WHERE h.rowid=?""",(occ,)).fetchone()
    if not source:
        raise ValueError('Unknown occurrence.')
    t=source['id']
    rev=db.execute("""SELECT r.*,l.revision AS newest FROM revisions r JOIN latest l
            ON l.feed=r.feed AND l.item=r.item WHERE r.thread=? ORDER BY r.id DESC LIMIT 1""",(t,)).fetchone()
    data=dict(kind=source['type'],related=[])
    if not rev:
        data['reused']=db.execute("""SELECT count(*) FROM repeat_threads r JOIN source s ON s.id=r.s
              WHERE r.original=? AND s.complete=1""",(t,)).fetchone()[0]
        return data
    data.update(feed=rev['feed'],revision=rev['id'],newest=rev['newest'],
                current=rev['id']==rev['newest'],detail=json.loads(rev['detail']))
    if source['type']=='catalog':
        # Only explicit, same-feed relationships. One hop prevents parent cycles.
        parent=data['detail'].get('parent')
        for row in db.execute("""SELECT r.item,r.detail,t.title,r.thread FROM latest l
              JOIN revisions r ON l.revision=r.id JOIN thread t ON r.thread=t.id
              WHERE l.feed=? AND r.item<>? ORDER BY r.item""",(rev['feed'],rev['item'])):
            relation=('parent' if row['item']==parent else
                      'child' if json.loads(row['detail']).get('parent')==rev['item'] else None)
            if relation:
                hit=db.execute('SELECT card,rowid FROM hit WHERE t=? ORDER BY rowid LIMIT 1',
                               (row['thread'],)).fetchone()
                if hit:
                    data['related'].append(dict(relation=relation,title=row['title'],id=hit[0],occurrence=hit[1]))
    return data
