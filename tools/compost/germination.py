"""Compare old requests with dated, unverified implementation leads. Read only."""
from datetime import date, datetime, timezone
import json
import re

import circulation
import digestion
import harvest
import pollination as pollen

# Deliberately small, inspectable vocabulary. A caller can replace it with literal needs.
TESTS={
    'local operation':'Disconnect the network and complete one small job using local inputs.',
    'resuming work':'Interrupt one job halfway. Resume it and compare the result with a clean run.',
    'duplicate control':'Submit the same input twice. Check that the result appears once.',
    'fair rotation':'Run a full cycle on three items and check when the least used one appears.',
    'retrieval':'Insert one known phrase and a distractor. Check that search returns the right source.',
    'preservation':'Restore a disposable copy and compare it with the original.',
    'translation':'Run one small example before and after conversion. Compare the outputs.',
    'media encoding':'Encode a short sample. Check playback, duration and output size.',
    'broadcast':'Play two short tracks in sequence and listen for gaps at the handoff.',
    'synchronization':'Change two offline copies, reconnect them and inspect the conflict.',
    'transcription':'Compare the transcript of ten seconds of speech with a manual transcript.',
    'publishing':'Build a one-page draft and inspect its links locally.',
    'identity':'Check that two test users see only their own records.',
    'captions':'Check the first and last caption against a short recording.',
}
GROUPS={k:pollen.FAMILIES[k] for k in TESTS if k in pollen.FAMILIES}
GROUPS.update({
    'synchronization':{'sync','synchronize','synchronization','resync'},
    'transcription':{'transcribe','transcript','transcription'},
    'publishing':{'publish','publishing','epub','typeset','typesetting'},
    'identity':{'identity','authentication','login','signin'},
    'captions':{'caption','captions','subtitles','vtt','srt'},
})
WORDS=re.compile(r'[^\W_]+',re.UNICODE)
MAX_NEEDS=8
SEEDS=40
CANDIDATES=64


def requirements(text,needs):
    if needs is None:
        tokens=set(WORDS.findall(text.casefold()))
        found=[]
        for name,aliases in GROUPS.items():
            hits=tokens & aliases
            if not hits:
                continue
            if (name=='fair rotation' and hits<={'neglected','forgotten','overlooked'}
                    and not tokens & {'track','tracks','song','songs','queue','rotation','turn','radio'}):
                continue
            found.append((name,sorted(aliases),sorted(hits)))
        return found
    if not isinstance(needs,list) or not 1<=len(needs)<=MAX_NEEDS:
        raise ValueError('Use one to eight requirements.')
    result={}
    for raw in needs:
        if not isinstance(raw,str) or len(raw)>60:
            raise ValueError('Each requirement can have up to 60 characters.')
        label=' '.join(WORDS.findall(raw.casefold()))
        if not label:
            raise ValueError('Enter a name or a short phrase.')
        result[label]=(label,sorted(GROUPS.get(label,[label])),[])
    return list(result.values())


def context(db,d,scope):
    """A modification time or an observed Git tip cannot establish creation time."""
    if scope=='pack':
        return d['stamp'],'selected source'
    kind,member=db.execute('SELECT s.type,t.member FROM thread t JOIN source s ON s.id=t.s WHERE t.id=?',
                           (d['t'],)).fetchone()
    if kind=='git' and not member.startswith('commit:'):
        row=db.execute('SELECT feed,detail FROM revisions WHERE thread=? ORDER BY id DESC LIMIT 1',
                       (d['t'],)).fetchone()
        if row:
            commit=json.loads(row['detail'])['commit']
            parent=db.execute("""SELECT n.stamp FROM revisions r JOIN node n ON n.t=r.thread
                WHERE r.feed=? AND r.item=? LIMIT 1""",(row['feed'],'commit:'+commit)).fetchone()
            if parent:
                return pollen.stamp(parent[0]),'observed Git tip'
    return d['stamp'],{'git':'commit time','documents':'file modified','notes':'note time',
                       'catalog':'catalog date'}.get(kind,'message time')


def cite(db,d,scope):
    out=circulation.cite(db,d,scope)
    when,basis=context(db,d,scope)
    out.update(date=pollen.date(when),basis=basis)
    return out


def evidence(db,d,scope):
    """Require actual code or a direct outcome signal on this specific answer."""
    if d['flag'] or d['branch']=='alternate':
        return None
    if scope=='archive' and db.execute('''SELECT 1 FROM revisions r
            WHERE r.thread=? AND NOT EXISTS(SELECT 1 FROM latest l JOIN revisions now
            ON now.id=l.revision WHERE l.feed=r.feed AND l.item=r.item AND now.thread=r.thread)
            LIMIT 1''',(d['t'],)).fetchone():
        return None
    notes=[]
    if d['role']=='assistant':
        for row in db.execute("""SELECT h.rowid FROM node n JOIN hit h
                ON h.t=n.t AND h.node=n.node AND h.card=n.msg
                WHERE n.t=? AND n.parent=? AND n.role='user' AND n.branch<>'alternate'
                ORDER BY h.rowid LIMIT 16""",(d['t'],d['node'])):
            reply=pollen.get(db,row[0])
            if reply['flag']:
                continue
            signal=digestion.signal(reply['body'])
            if signal!='unclear':
                notes.append((signal,reply))
    issue=next(((s,r) for s,r in notes if s!='positive'),None)
    signal,reply=issue or next(iter(notes),(None,None))
    when,basis=context(db,d,scope)
    if not issue and d['kind']!='code':
        if not reply:
            return None
        # A proposal is only a reported lead once there is a dated reply.
        when=reply['stamp'] if reply['stamp'] and (not when or reply['stamp']>=when) else None
        basis='human reply'
    return dict(source=cite(db,d,scope),stamp=when,basis=basis,signal=signal,
                reply=cite(db,reply,scope) if reply else None,conflict=bool(issue))


def pool(db,terms,scope):
    query=' OR '.join('"'+word+'"' for word in terms)
    # Avoid letting many copies of one archived answer occupy the whole shortlist.
    sql="""SELECT w.rowid FROM words w JOIN card c ON c.id=w.rowid
        WHERE words MATCH ? AND c.flag=0
        AND (c.kind='code' OR EXISTS(
            SELECT 1 FROM hit h JOIN node n ON n.t=h.t AND n.node=h.node
            WHERE h.card=c.id AND n.role='assistant'
            AND EXISTS(SELECT 1 FROM node z WHERE z.t=h.t AND z.parent=h.node AND z.role='user')))
        ORDER BY (c.kind='code') DESC,rank,w.rowid LIMIT ?"""
    results=[]
    for card, in db.execute(sql,(query,CANDIDATES)):
        for occ, in db.execute("""SELECT h.rowid FROM hit h JOIN thread t ON h.t=t.id
                JOIN source s ON s.id=t.s JOIN node n ON n.t=h.t AND n.node=h.node
                WHERE h.card=? AND s.complete=1 AND n.branch<>'alternate'
                ORDER BY n.stamp IS NULL,n.stamp,h.rowid LIMIT 8""",(card,)):
            d=pollen.get(db,occ)
            body=' '+' '.join(WORDS.findall(d['body'].casefold()))+' '
            hits=[w for w in terms if ' '+w+' ' in body]
            if hits and (item:=evidence(db,d,scope)):
                results.append(dict(item,terms=hits,cid=d['cid'],normalized=d['normalized']))
    return results


def assess(seed,label,clues,options,baseline):
    candidates=[x for x in options if x['cid']!=seed['cid'] and x['normalized']!=seed['normalized']]
    # Repeated copies of the same content do not make an old capability new again.
    previous=[x for x in candidates if x['stamp'] and x['stamp']<=baseline and not x['conflict']]
    dated=[x for x in candidates if x['stamp'] and not x['conflict']]
    conflicts=[x for x in candidates if x['conflict']]
    status='missing'
    best=None
    if dated:
        best=min(previous or dated,key=lambda x:(x['stamp'],x['source']['ref']['locator']))
        status='earlier' if previous else 'new'
    elif candidates:
        best=candidates[0]
        status='undated'
    if conflicts:
        best=conflicts[0]
        status='review'
    row=dict(need=label,clues=clues,status=status,lead=None,
             trial=TESTS.get(label,f'Try “{label}” on one disposable input and compare it with a known result.'))
    if best:
        row['lead']={k:best[k] for k in ('source','terms','basis','reply','signal')}
        row['lead']['date']=pollen.date(best['stamp'])
    return row


def scan(db,occ=None,query='',needs=None,since='',limit=5):
    return _scan(db,'archive',occ,query,needs,since,limit)


def scan_pack(folder,card=None,query='',needs=None,since='',limit=5):
    with circulation.projection(harvest.cards(folder)) as db:
        occ=None
        if card is not None:
            row=db.execute('SELECT h.rowid FROM hit h JOIN card c ON c.id=h.card WHERE c.hash=?',(card,)).fetchone()
            if not row:
                raise ValueError('Choose a card hash from this pack.')
            occ=row[0]
        return _scan(db,'pack',occ,query,needs,since,limit)


def _scan(db,scope,occ,query,needs,since,limit):
    if (type(limit)!=int or not 1<=limit<=10 or not isinstance(query,str) or len(query)>240 or
            not isinstance(since,str) or (occ is not None and (type(occ)!=int or occ<1))):
        raise ValueError('Choose a source, search up to 240 characters and request 1–10 ideas.')
    if needs is not None:
        requirements('',needs)
    cutoff=0
    if since:
        day=date.fromisoformat(since)
        cutoff=datetime(day.year,day.month,day.day,tzinfo=timezone.utc).timestamp()
    if occ is not None:
        seeds=[pollen.get(db,occ)]
    else:
        seeds=circulation.seeds(db,'workbench',query)[:SEEDS]
    cache={}
    items=[]
    skipped=0
    for seed in seeds:
        when,_=context(db,seed,scope)
        if seed['flag'] or seed['branch']=='alternate' or not when:
            if occ is not None:
                raise ValueError('Select a dated, unflagged idea outside alternate branches.')
            skipped+=1
            continue
        requested=requirements(seed['body'],needs)
        baseline=max(cutoff,when)
        rows=[]
        for label,terms,clues in requested[:MAX_NEEDS]:
            key=tuple(terms)
            if key not in cache:
                cache[key]=pool(db,terms,scope)
            rows.append(assess(seed,label,clues,cache[key],baseline))
        gained=[r for r in rows if r['status']=='new']
        if not gained and occ is None:
            continue
        before=sum(r['status']=='earlier' for r in rows)
        recent=max(gained,key=lambda r:r['lead']['date'],default=None)
        focus=next((r for state in ('review','missing','undated')
                    for r in rows if r['status']==state),recent or next(iter(rows),None))
        action='Enter the capabilities this idea needs.'
        if focus:
            prefix={'review':'Resolve the reported failure first. ','missing':'Find or build a small example. ',
                    'undated':'Check the source date first. '}.get(focus['status'],'')
            action=prefix+focus['trial']
            if focus is recent and len(rows)>1:
                action+=' Then repeat with the other parts connected and compare the result.'
        refs={r['lead']['source']['ref']['card'] for r in rows if r['status'] in ('new','earlier')}
        items.append(dict(idea=cite(db,seed,scope),baseline=pollen.date(baseline),before=before,
                          latest_gain=recent['lead']['date'] if recent else None,
                          gained=len(gained),covered=before+len(gained),total=len(rows),
                          distinct_cards=len(refs),more_needs=len(requested)>MAX_NEEDS,
                          requirements=rows,next_test=action))
    items.sort(key=lambda r:r['latest_gain'] or '',reverse=True)
    items.sort(key=lambda r:(-r['gained'],-r['covered']/max(1,r['total'])))
    return dict(schema='static.germination/1',scope=scope,examined=len(seeds),skipped=skipped,
                items=items[:limit],coverage='bounded',verification='unverified',execution='NONE')
