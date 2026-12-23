import hashlib,json,sys,zipfile,stat
from pathlib import Path,PurePosixPath

def digest(b): return hashlib.sha256(b).hexdigest()
def canonical(v): return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def index(path):
    path=Path(path); records=[]; seen=set(); total=0
    with zipfile.ZipFile(path) as z:
        if len(z.infolist())>10000: raise ValueError('entry limit')
        for i in z.infolist():
            n=i.filename; p=PurePosixPath(n)
            if n in seen or p.is_absolute() or '..' in p.parts or '\\' in n or ':' in n or str(p)!=n.rstrip('/') or stat.S_ISLNK(i.external_attr>>16): raise ValueError('unsafe entry: '+n)
            seen.add(n)
            if i.is_dir(): continue
            total+=i.file_size
            if total>100_000_000 or i.file_size>30_000_000: raise ValueError('size limit')
            b=z.read(i); records.append({'path':n,'bytes':len(b),'sha256':digest(b),'kind':'skill' if p.name=='SKILL.md' else 'support'})
    body={'schema':'phi.genome/1','archive_sha256':digest(path.read_bytes()),'files':sorted(records,key=lambda r:r['path']),'authority':'NONE','execution':'NOT_PERFORMED'}
    return dict(body,genome_sha256=digest(canonical(body)))
if __name__=='__main__': print(json.dumps(index(sys.argv[1]),indent=2))
