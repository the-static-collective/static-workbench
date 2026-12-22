"""Read-only views over Compost 001. Every link follows a specific occurrence."""
import hashlib
import json
import re

POSITIVE = re.compile(
    r"\b(?:(?:it|this|that|finally|now) (?:works|worked|landed|passed)|"
    r"tests? passed|problem solved|issue resolved|fixed it|that did it)\b", re.I)
NEGATIVE = re.compile(
    r"\b(?:(?:it|this|that) (?:failed|broke|didn['’]?t work|doesn['’]?t work)|"
    r"still (?:broken|failing|fails|doesn['’]?t work)|tests? failed|"
    r"no longer works|broke again|didn['’]?t fix it)\b", re.I)
DOUBT = re.compile(
    r"\b(?:if|maybe|hope|suppose|assuming|unless|unsure|not|never|guess|thought|"
    r"apparently|whether|when|claimed|said|wrong|correction|but|except|however)\b"
    r"|[?«»“”\x22]|^\s*>|```|~~~", re.I | re.M)

def signal(body):
    """Classify a short first-person reply conservatively. Never evidence of a test."""
    yes, no = bool(POSITIVE.search(body)), bool(NEGATIVE.search(body))
    if yes and no:
        return 'mixed'
    if len(body)>600 or DOUBT.search(body):
        return 'unclear'
    return 'positive' if yes else 'negative' if no else 'unclear'

# Indexed filters bound candidate work. Only the human role can supply feedback.
CUES = ' OR '.join('"' + s + '"' for s in (
    'worked','works','landed','passed','failed','broken','broke','fix','fixed',
    'work','failing','fails','solved','resolved','that did it','wrong','correction'))

def discover(db, mode='feedback', q='', limit=25, offset=0, branch='', role='', tag=''):
    if mode not in ('feedback','loose','history'):
        raise ValueError('Choose feedback, loose, or history.')
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError('Invalid page')
    where=['s.complete=1']
    args=[]
    if mode=='feedback':
        where.extend(["n.role='user'", "n.msg IN (SELECT rowid FROM words WHERE words MATCH ?)"])
        args.append(CUES)
    elif mode=='loose':
        where.extend(["n.msg IN (SELECT card FROM tag WHERE label='idea')",
                      "NOT EXISTS (SELECT 1 FROM node child WHERE child.t=n.t AND child.parent=n.node)"])
    if q.strip():
        terms=re.findall(r'\w+',q[:300])[:16]
        if not terms:
            return []
        fts=' AND '.join('"'+word+'"' for word in terms)
        # Project context may be in the prompt, far from a terse reply.
        where.append("""n.t IN (SELECT rowid FROM titles WHERE titles MATCH ?
                          UNION SELECT h2.t FROM hit h2 WHERE h2.card IN
                          (SELECT rowid FROM words WHERE words MATCH ?))""")
        args.extend((fts,fts))
    if branch:
        where.append('n.branch=?')
        args.append(branch)
    if role:
        where.append('n.role=?')
        args.append(role)
    if tag:
        where.append('n.msg IN (SELECT card FROM tag WHERE label=?)')
        args.append(tag)
    stmt="""SELECT h.rowid occurrence,n.msg id,n.role,n.branch,n.stamp,t.title,
                   c.saved,c.lang,substr(c.body,1,601) sample
            FROM node n JOIN thread t ON t.id=n.t JOIN source s ON s.id=t.s
            JOIN card c ON c.id=n.msg JOIN hit h ON h.t=n.t AND h.node=n.node AND h.card=n.msg
            WHERE """+' AND '.join(where)+' ORDER BY n.stamp DESC, h.rowid DESC'
    out=[]
    for row in db.execute(stmt,args):
        item=dict(row)
        sample=item.pop('sample')
        labels=[r[0] for r in db.execute('SELECT label FROM tag WHERE card=?',(row['id'],))]
        if mode=='feedback':
            if not (POSITIVE.search(sample) or NEGATIVE.search(sample) or 'feedback' in labels):
                continue
            labels=['reported '+signal(sample)]
        if offset:
            offset-=1
            continue
        item.update(preview=sample[:290],tags=labels)
        out.append(item)
        if len(out)==limit:
            break
    return out

def trail(db, occ):
    anchor=db.execute("""SELECT h.t,h.node,t.cid,t.title,t.token,t.origin,t.member,t.idx,s.complete
        FROM hit h JOIN thread t ON h.t=t.id JOIN source s ON s.id=t.s WHERE h.rowid=?""",
        (occ,)).fetchone()
    if not anchor or not anchor['complete']:
        raise ValueError('Choose a valid occurrence from a completed input.')
    t,key=anchor['t'],anchor['node']
    seen=set()
    path=[]
    stop='root'
    while key is not None:
        if key in seen:
            stop='cycle'
            break
        if len(seen)>=128 or len(path)>=24:
            stop='window'
            break
        seen.add(key)
        row=db.execute("""SELECT n.parent,n.role,n.stamp,n.branch,n.node,n.msg id,h.rowid occurrence,
                    c.hash,substr(c.body,1,601) sample
            FROM node n LEFT JOIN card c ON c.id=n.msg
            LEFT JOIN hit h ON h.t=n.t AND h.node=n.node AND h.card=n.msg
            WHERE n.t=? AND n.node=?""",(t,key)).fetchone()
        if not row:
            stop='missing parent'
            break
        key=row['parent']
        if row['id'] is None:
            # Do not attribute a human reply across another hidden human or assistant turn.
            if row['role'] in ('user','assistant'):
                stop='unavailable turn'
                break
            continue
        step=dict(row)
        body=step.pop('sample')
        labels={r[0] for r in db.execute('SELECT label FROM tag WHERE card=?',(row['id'],))}
        step['preview']=body[:600]
        step['code']=[dict(r) for r in db.execute("""SELECT h.rowid occurrence,c.id,c.lang
              FROM hit h JOIN card c ON c.id=h.card WHERE h.t=? AND h.node=? AND c.kind='code'
              ORDER BY h.start LIMIT 16""",(t,step['node']))]
        if step['role']=='user' and ('feedback' in labels or POSITIVE.search(body) or NEGATIVE.search(body)):
            step.update(stage='feedback',signal=signal(body))
        elif step['role']=='user':
            step['stage']='problem' if 'problem' in labels else 'request'
        elif step['role']=='assistant':
            step['stage']='possible fix' if step['code'] or 'solution' in labels else 'response'
        else:
            step['stage']='note'
        path.append(step)
        if len(path)>1 and step['stage'] in ('request','problem'):
            stop='nearest request'
            break
    path.reverse()
    for prev,step in zip(path,path[1:]):
        if step['stage']=='feedback' and prev['role']=='assistant':
            step['reply_to']=prev['occurrence']
    return dict(schema='static.trail/1',anchor=occ,source=dict(anchor),steps=path,
                boundary=stop,verification='unverified')

def motif_case(db,occ):
    """Create an unreviewed Reasoning Spine input. Do not carry any archive prose."""
    trace=trail(db,occ)
    if not trace['steps'] or trace['boundary'] in ('cycle','missing parent'):
        raise ValueError('No intact reply path.')
    feedback=trace['steps'][-1]
    if feedback['stage']!='feedback' or not feedback.get('reply_to'):
        raise ValueError('Select a human feedback occurrence following an assistant reply.')
    attempt=trace['steps'][-2]
    source=trace['source']
    def digest(*parts):
        return hashlib.sha256(json.dumps(parts,ensure_ascii=False).encode()).hexdigest()
    pair=digest(source['cid'],attempt['node'],attempt['hash'],feedback['node'],feedback['hash'])
    # A repeated export or repeated reply from the same conversation is not a new witness.
    outcome={'positive':'yes','negative':'no'}.get(feedback['signal'],'unknown')
    return {
        'question':f'Does the candidate change in pair {pair[:12]} resolve the original issue today?',
        'goal':'Decide whether to reuse this candidate after independent review and a controlled comparison.',
        'hypotheses':[
            {'id':'change-required','predictions':{'with-change':'yes','baseline':'no'}},
            {'id':'already-works','predictions':{'with-change':'yes','baseline':'yes'}},
            {'id':'issue-persists','predictions':{'with-change':'no','baseline':'no'}},
            {'id':'regression','predictions':{'with-change':'no','baseline':'yes'}}],
        'tests':[{'id':'archive-report'},{'id':'baseline'},{'id':'with-change'}],
        'reports':[{'source_root':digest(source['cid']),'test':'archive-report',
                    'outcome':outcome,'status':'reported'}],
        'compost':{'schema':'static.compost.motif/1','pair':pair,
                   'attempt_hash':attempt['hash'],'feedback_hash':feedback['hash'],
                   'signal':feedback['signal'],'execution':'NONE','admission':'NONE'}}
