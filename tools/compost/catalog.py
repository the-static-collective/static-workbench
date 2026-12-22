"""Read only explicitly mapped song fields. Never download an asset or follow a link."""
import csv
import io
from itertools import islice
import json
from datetime import datetime
from pathlib import Path
import zipfile

from sources import sha

MAX_BYTES=64*1024*1024
FIELDS={
    'id':('id','song_id','clip_id','track_id','uuid'),
    'title':('title','name','song_title','track_name'),
    'lyrics':('lyrics','metadata.lyrics','lyrics_text'),
    'prompt':('prompt','metadata.prompt','description','metadata.description'),
    'style':('style','metadata.style','genres','tags','metadata.tags'),
    'album':('album.title','album.name','album','collection'),
    'created':('created_at','created','date','timestamp'),
    'duration':('metadata.duration','duration','duration_seconds'),
    'parent':('parent_id','source_id','parent.id','metadata.source_clip_id','source.id'),
    'version':('version','metadata.type','origin','model_name'),
    'artist':('artist','handle','author'),
}
SUFFIXES=('.json','.csv','.tsv','.jsonl','.ndjson')


class AmbiguousRoot(ValueError):
    def __init__(self,choices):
        self.choices=choices
        super().__init__('Several possible song lists. Set root in the mapping.')


def flatten(row,prefix='',depth=0):
    if depth>10:
        raise ValueError('Catalog nesting exceeds ten levels.')
    out={}
    for key,value in row.items():
        if not isinstance(key,str):
            raise ValueError('Check for missing column names or extra columns.')
        name=prefix+key
        sub=flatten(value,name+'.',depth+1) if isinstance(value,dict) else {name:value}
        if sub.keys() & out.keys():
            raise ValueError('Ambiguous nested field names.')
        out.update(sub)
    return out


def read_bytes(path,member=None):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            entries=[f for f in z.infolist() if f.filename.lower().endswith(SUFFIXES)
                     and (member is None or f.filename==member)]
            if len(entries)!=1:
                raise ValueError('Choose exactly one catalog member in the mapping. Use shape first.')
            item=entries[0]
            if item.file_size>MAX_BYTES:
                raise ValueError('Catalog member exceeds 64 MiB.')
            return item.filename,z.read(item)
    if member:
        raise ValueError('Member selection needs a ZIP.')
    if path.stat().st_size>MAX_BYTES:
        raise ValueError('Catalog exceeds 64 MiB. Split it into separate feeds.')
    return path.name,path.read_bytes()


def rows(name,data,root=None):
    suffix=Path(name).suffix.lower()
    text=data.decode('utf-8-sig')
    if suffix in ('.csv','.tsv'):
        reader=csv.DictReader(io.StringIO(text,newline=''),delimiter=',' if suffix=='.csv' else '\t')
        if len(reader.fieldnames or [])!=len(set(reader.fieldnames or [])):
            raise ValueError('Duplicate catalog headers.')
        stream=reader
    elif suffix in ('.jsonl','.ndjson'):
        stream=(json.loads(line) for line in io.StringIO(text) if line.strip())
    else:
        value=json.loads(text)
        if root is not None:
            for field in root.split('.') if root else ():
                value=value[field]
        elif isinstance(value,dict):
            choices=[k for k in ('items','songs','tracks','clips','data','results') if isinstance(value.get(k),list)]
            if len(choices)>1:
                raise AmbiguousRoot(choices)
            if choices:
                value=value[choices[0]]
        stream=value if isinstance(value,list) else [value]
    for row in stream:
        if not isinstance(row,dict):
            raise ValueError('Expected one object per song. Check the list root.')
        yield row


def field_names(row):
    return {k.casefold().strip().replace(' ','_'):k for k in row}


def mapping(row,overrides):
    names=field_names(row)
    out={}
    for key,aliases in FIELDS.items():
        if key in overrides:
            if overrides[key] is not None:
                out[key]=overrides[key]
            continue
        for alias in aliases:
            if alias in names:
                out[key]=names[alias]
                break
    return out


def shape(path,config=None):
    """Report file/field names and types, without printing song values."""
    config=config or {}
    if not config.get('member') and zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            files=[f.filename for f in z.infolist() if f.filename.lower().endswith(SUFFIXES)]
        if len(files)!=1:
            return dict(candidates=files[:100],count=len(files))
    name,data=read_bytes(path,config.get('member'))
    sample={}
    try:
        for row in islice(rows(name,data,config.get('root')),20):
            for k,v in flatten(row).items():
                sample.setdefault(k,set()).add(type(v).__name__)
    except AmbiguousRoot as exc:
        return dict(member=name,roots=exc.choices)
    return dict(member=name,fields={k:sorted(v) for k,v in sample.items()},
                mapping=mapping(sample,config.get('fields',{})))


def scalar(value):
    if value is None:
        return ''
    if isinstance(value,list):
        return ', '.join(str(v) for v in value if isinstance(v,(int,float,str)))
    if isinstance(value,(str,int,float)):
        return str(value).strip()
    raise ValueError('Map a text or number field.')


def timestamp(value):
    try:
        if value.replace('.','',1).isdigit():
            t=float(value)
            return t/1000 if t>1e11 else t
        dt=datetime.fromisoformat(value.replace('Z','+00:00'))
        if dt.tzinfo is not None:
            return dt.timestamp()
    except (ValueError,OverflowError,OSError):
        pass
    return None


def songs(path,config):
    if set(config)-{'root','member','fields'} or not isinstance(config.get('fields',{}),dict):
        raise ValueError('Use root, member and fields in the mapping.')
    overrides=config.get('fields',{})
    if set(overrides)-FIELDS.keys():
        raise ValueError('Unknown target. See catalog.FIELDS.')
    name,data=read_bytes(path,config.get('member'))
    digest=sha(data)
    seen=set()
    available=set()
    for idx,row in enumerate(rows(name,data,config.get('root'))):
        flat=flatten(row)
        available.update(flat)
        fields={k:scalar(flat.get(v)) for k,v in mapping(flat,overrides).items()}
        key=fields.get('id')
        if not key or not fields.get('title'):
            raise ValueError(f'Row {idx+1} needs a stable song ID and title. Use shape to check the mapping.')
        if key in seen:
            raise ValueError(f'Duplicate song ID at row {idx+1}. Supply a unique version ID.')
        seen.add(key)
        body='\n'.join(f'{k.title()} · {fields[k]}' for k in FIELDS if fields.get(k))
        token=sha(json.dumps(row,ensure_ascii=False,sort_keys=True).encode())
        yield key,sha(body.encode()),name,idx,token,digest,fields['title'],'Song\n'+body,timestamp(fields.get('created','')),fields.get('parent') or None
    if not seen:
        raise ValueError('Empty catalog. Previous observations kept.')
    if any(v is not None and v not in available for v in overrides.values()):
        raise ValueError('Mapped field missing from all rows. Run shape to check columns.')
