"""Streaming sources for Static Compost. Only read the original file."""
import hashlib
import json
import re
import sqlite3
import zipfile
from pathlib import Path

MEMBER = re.compile(r"conversations(?:[-_]?\d+)?\.json$", re.I)
MAX = 128 * 1024**2
BLOCK = 1024**2
SPECIAL = re.compile(rb'["{}\\]')
NONSPACE = re.compile(rb'[^ \r\n\t]')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(path, progress):
    size = path.stat().st_size
    h = hashlib.sha256()
    with path.open('rb') as f:
        while block := f.read(4*BLOCK):
            h.update(block)
            if f.tell() % (128*BLOCK) == 0:
                progress(f"Fingerprinting {f.tell()*100//max(1,size)}%")
    return h.hexdigest()

def objects(stream, limit=MAX):
    """One object or an array of objects. Check delimiters even at block edges."""
    state = "first"
    depth = 0
    quoted = escape = False
    data = bytearray()
    first = True
    while buf := stream.read(BLOCK):
        if first:
            buf = buf.removeprefix(b'\xef\xbb\xbf')
            first = False
        i = 0
        while i < len(buf):
            if not depth:
                m = NONSPACE.search(buf, i)
                if not m:
                    break
                i = m.start()
                c = buf[i]
                if state == "first" and c == 91:
                    state = "empty"
                elif state in ("empty","comma") and c == 93:
                    state = "done"
                elif state == "comma" and c == 44:
                    state = "value"
                elif state in ("first","empty","value") and c == 123:
                    state = "single" if state == "first" else "array"
                    depth = 1
                    data.append(c)
                else:
                    raise ValueError("Unexpected JSON delimiter or unsupported conversation layout")
                i += 1
                continue
            start = i
            if escape:
                i += 1
                escape = False
            while i < len(buf):
                m = SPECIAL.search(buf,i)
                if not m:
                    i = len(buf)
                    break
                i = m.start()+1
                c = buf[i-1]
                if c == 34:
                    quoted = not quoted
                elif quoted and c == 92:
                    if i == len(buf):
                        escape = True
                    else:
                        i += 1
                elif not quoted and c == 123:
                    depth += 1
                elif not quoted and c == 125:
                    depth -= 1
                    if not depth:
                        break
            if len(data)+i-start > limit:
                raise ValueError(f"One conversation exceeds {limit//1024**2} MiB. No record silently skipped.")
            data.extend(buf[start:i])
            if not depth:
                state = "done" if state == "single" else "comma"
                yield json.loads(data.decode("utf8")), sha(data)
                data.clear()
    if depth or state != "done":
        raise ValueError("Incomplete JSON. Check the original source.")

def inventory(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            members = [i for i in z.infolist() if MEMBER.fullmatch(i.filename.replace(chr(92),'/').split('/')[-1])]
            if not members:
                raise ValueError("No conversations JSON found. Choose the original data export ZIP.")
            if len(set(i.filename for i in members)) != len(members):
                raise ValueError("Duplicate conversation file names in ZIP")
            return 'zip', [(i.filename,i.file_size) for i in members], len(z.infolist())-len(members)
    if path.suffix.lower() in ('.sqlite3','.db','.sqlite'):
        return 'blackstar', [('Black Star', path.stat().st_size)], 0
    if path.suffix.lower() in ('.jsonl','.ndjson'):
        return 'notes', [('notes',path.stat().st_size)], 0
    return 'json', [('json',path.stat().st_size)], 0

# Adapted from The Static Collective / black-star, chatarchive/stream.py.
def extract_text(content):
    if isinstance(content,str):
        return content
    if not isinstance(content,dict):
        return ''
    pieces = [content.get(k) for k in ('text','result','code')]
    for part in content.get('parts') or []:
        if isinstance(part,str):
            pieces.append(part)
        elif isinstance(part,dict) and part.get('content_type') not in ('image_asset_pointer','image_url','audio_asset_pointer'):
            pieces.extend(part.get(k) for k in ('text','content','code','transcript'))
    return '\n'.join(dict.fromkeys(x for x in pieces if isinstance(x,str) and x))

def records(conv, token):
    mapping = conv.get('mapping')
    if not isinstance(mapping,dict):
        raise ValueError("Expected a ChatGPT conversation with a mapping field")
    cid = str(conv.get('id') or conv.get('conversation_id') or token)
    rows = []
    for key,node in mapping.items():
        node = node or {}
        msg = node.get('message') or {}
        role = (msg.get('author') or {}).get('role','')
        content = msg.get('content') or {}
        ctype = content.get('content_type','') if isinstance(content,dict) else 'text'
        visible = (role in ('user','assistant') and msg.get('recipient') in (None,'all','')
                   and not (msg.get('metadata') or {}).get('is_visually_hidden_from_conversation')
                   and ctype in ('','text','multimodal_text','code','audio_transcription'))
        rows.append((key,node.get('parent'),role,msg.get('create_time'),ctype,extract_text(content) if visible else ''))
    return cid,str(conv.get('title') or '(untitled)'),conv.get('current_node'),rows

def from_blackstar(path):
    if any(Path(str(path)+s).exists() and Path(str(path)+s).stat().st_size for s in ('-wal','-journal')):
        raise ValueError("Close Black Star and checkpoint its database before importing.")
    db = sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        for eid,origin in db.execute('SELECT id,sha256 FROM exports ORDER BY id'):
            if db.execute("SELECT count(*) FROM archive_members WHERE export_id=? AND member_kind='conversation-json' AND sha256 IS NULL",(eid,)).fetchone()[0]:
                raise ValueError("Black Star has an unfinished conversation import")
            for cid,title,cur,member,idx,token in db.execute('SELECT conversation_id,title,current_node,source_member,source_index,object_token_sha256 FROM conversations WHERE export_id=? ORDER BY source_member,source_index',(eid,)):
                rows = list(db.execute("""SELECT n.node_id,n.parent_id,m.author_role,m.create_time,m.content_type,
                   CASE WHEN m.author_role IN ('user','assistant') AND coalesce(m.recipient,'all') IN ('all','')
                   AND m.content_type IN ('','text','multimodal_text','code','audio_transcription') THEN m.text ELSE '' END
                   FROM nodes n LEFT JOIN messages m USING(export_id,conversation_id,node_id)
                   WHERE n.export_id=? AND n.conversation_id=?""",(eid,cid)))
                yield token,(cid,title,cur,rows),(origin,member,idx)
    finally:
        db.close()

def read(path,kind,name,skip):
    if kind=='blackstar':
        for i,result in enumerate(from_blackstar(path)):
            if i>=skip:
                yield result
    elif kind=='notes':
        with path.open('rb') as f:
            for i,line in enumerate(iter(lambda: f.readline(MAX+1), b'')):
                if len(line)>MAX:
                    raise ValueError("Oversized JSONL record")
                if i<skip:
                    continue
                obj = json.loads(line)
                body = obj['text']
                if not isinstance(body,str):
                    raise ValueError("Note text must be a string")
                yield sha(line),(str(obj.get('id') or i),str(obj.get('title') or 'Note'),'note',
                    [('note',None,'note',obj.get('time'),'text',body)]),None
    else:
        def visit(f):
            for i,(obj,token) in enumerate(objects(f)):
                if i>=skip:
                    yield token,records(obj,token),None
        if kind=='zip':
            with zipfile.ZipFile(path) as z, z.open(name) as f:
                yield from visit(f)
        else:
            with path.open('rb') as f:
                yield from visit(f)
