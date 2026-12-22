"""Bounded local document and code readers. No extraction or active content."""
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree
import io
import os
import zipfile

MAX=4*1024*1024
CODE=dict(zip('py js mjs cjs ts tsx jsx rs go c h cpp hpp cs php java kt swift rb sh bash ps1 sql css lua dart r scala ex vue svelte'.split(),
              'python javascript javascript javascript typescript tsx jsx rust go c c cpp cpp csharp php java kotlin swift ruby sh bash powershell sql css lua dart r scala elixir vue svelte'.split()))
TEXT={'md','mdx','markdown','txt','rst','org','adoc','logbook','html','htm','lyric','lyrics','srt','vtt','docx','odt'}
EXCLUDE={'node_modules','dist','build','target','__pycache__','venv','vendor','coverage','packs',
         'static-compost-private','demo-only','__macosx','private','secrets','credentials'}


def allowed(name):
    path=PurePosixPath(name.replace('\\','/'))
    if path.is_absolute() or any(s.startswith('.') or s.lower() in EXCLUDE for s in path.parts):
        return False
    if any(k in path.name.lower() for k in ('password','secret','credential','private_key','access_token','.min.')):
        return False
    ext=path.suffix.lower()[1:]
    return ext in TEXT or ext in CODE


class Visible(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip=0
        self.pieces=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','head','template','noscript'):
            self.skip+=1
        if tag in ('p','li','div','br','h1','h2','h3','pre'):
            self.pieces.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style','head','template','noscript'):
            self.skip=max(0,self.skip-1)
    def handle_data(self,data):
        if not self.skip:
            self.pieces.append(data)


def decode(name,raw):
    ext=Path(name).suffix.lower()[1:]
    if ext in ('docx','odt'):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            member='word/document.xml' if ext=='docx' else 'content.xml'
            if z.getinfo(member).file_size>MAX:
                raise ValueError('Document XML exceeds 4 MiB.')
            xml=z.read(member)
            if b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper():
                raise ValueError('Unsupported XML declarations.')
            tree=ElementTree.fromstring(xml)
            text='\n'.join(''.join(el.itertext()) for el in tree.iter() if el.tag.split('}')[-1] in ('p','h'))
    else:
        text=raw.decode('utf-8-sig')
        if '\0' in text:
            raise ValueError('Binary data in a text file.')
        if ext in ('html','htm'):
            parser=Visible()
            parser.feed(text)
            parser.close()
            text=''.join(parser.pieces)
    return ('code/'+CODE[ext] if ext in CODE else 'text'),text


def linked(path):
    return path.is_symlink() or bool(getattr(path.lstat(),'st_file_attributes',0)&0x400)


def files(path,store,skips):
    def skip(reason):
        skips[reason]+=1
    def fail(exc):
        raise exc
    if path.is_dir():
        if path==store or store in path.parents:
            raise ValueError('Choose a source outside the private store.')
        for base,dirs,names in os.walk(path,followlinks=False,onerror=fail):
            root=Path(base)
            if 'manifest.json' in names and 'cards.jsonl' in names:
                dirs.clear()
                skip('harvest')
                continue
            dirs[:]=sorted(d for d in dirs if not d.startswith('.') and d.lower() not in EXCLUDE
                           and not linked(root/d) and (root/d).resolve()!=store)
            for name in sorted(names):
                f=root/name
                relative=f.relative_to(path).as_posix()
                if not allowed(relative) or linked(f) or not f.is_file():
                    skip('excluded')
                    continue
                st=f.stat()
                if st.st_size>MAX:
                    skip('oversize')
                    continue
                with f.open('rb') as stream:
                    raw=stream.read(MAX+1)
                if len(raw)>MAX or st.st_mtime_ns!=f.stat().st_mtime_ns or st.st_size!=len(raw):
                    raise ValueError('Source changed while reading. Refresh again.')
                yield relative,raw,st.st_mtime
    elif path.suffix.lower()=='.zip':
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                if not allowed(info.filename) or (info.external_attr>>16)&0o170000==0o120000:
                    skip('excluded')
                elif info.file_size>MAX:
                    skip('oversize')
                else:
                    yield info.filename,z.read(info),None
    elif allowed(path.name) and path.stat().st_size<=MAX:
        yield path.name,path.read_bytes(),path.stat().st_mtime
    else:
        raise ValueError('Choose a matching document, local folder or Markdown ZIP.')
