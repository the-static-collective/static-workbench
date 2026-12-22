"""Read an approved local pack without the private index. Python standard library only."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

VIEWS={
    'workshop':{'code','problem','solution','feedback'},
    'studio':{'creative','humor','idea'},
    'study':{'research','idea','feedback'},
    'all':set()
}

def cards(folder,view='all',query=''):
    folder=Path(folder)
    meta=json.loads((folder/'manifest.json').read_text(encoding='utf8'))
    if meta['schema']!='static.harvest/1':
        raise ValueError('Unsupported pack version')
    with (folder/'cards.jsonl').open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=meta['sha256']['cards.jsonl']:
            raise ValueError('Card file differs from manifest')
        f.seek(0)
        count=0
        for line in f:
            card=json.loads(line)
            count+=1
            if card['schema']!='static.compost/1':
                raise ValueError('Unknown card version')
            if VIEWS[view] and not VIEWS[view].intersection(card['labels']):
                continue
            haystack=(card['text']+' '+card['note']).casefold()
            if all(word in haystack for word in query.casefold().split()):
                yield card
        if count!=meta['cards']:
            raise ValueError('Wrong card count')

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('view',choices=list(VIEWS),nargs='?',default='all')
    parser.add_argument('query',nargs='?',default='')
    args=parser.parse_args()
    for c in cards(args.folder,args.view,args.query):
        print(json.dumps(c,ensure_ascii=False))
