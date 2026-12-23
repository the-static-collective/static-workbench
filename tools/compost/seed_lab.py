"""A standalone Seed Factory lab. Use Python 3.11+. Never imports the recovered text."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import runpy
import sys

BASE=Path(__file__).resolve().parent


def read(name):
    return json.loads((BASE/name).read_text(encoding='utf8'))


def inventory(root):
    rows=[]
    for path in sorted(root.rglob('*'),key=lambda p:p.relative_to(root).as_posix()):
        if path.is_symlink():
            raise ValueError('Remove links before taking a project snapshot.')
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError('Only ordinary files can be inventoried.')
        with path.open('rb') as f:
            digest=hashlib.file_digest(f,'sha256').hexdigest()
        rows.append(dict(path=path.relative_to(root).as_posix(),size=path.stat().st_size,sha256=digest))
    return dict(schema='static.human-terminal-receipt/v1',engine='Static Compost Seed Factory 008',
                status='complete',scope='files',exclude=[],request='Compare experiment files',
                completedAt=datetime.now(timezone.utc).isoformat(),manifest=rows)


def verify():
    original=read('../human-terminal-receipt.json')
    if original['schema']!='static.human-terminal-receipt/v1' or original['status']!='complete':
        raise ValueError('Invalid project baseline.')
    def index(rows):
        return {r['path']:(r['size'],r['sha256']) for r in rows}
    old=index(original['manifest'])
    now=index(inventory(BASE)['manifest'])
    return dict(added=sorted(now.keys()-old.keys()),missing=sorted(old.keys()-now.keys()),
                changed=sorted(k for k in now.keys() & old.keys() if now[k]!=old[k]))


def test():
    # Only the explicitly invoked, local adapter runs. The factory never calls this function.
    cases=read('acceptance.json')
    parts=read('experiment.json')['parts']
    expected=[(p['id'],p['need']) for p in parts]+[('integration','integration')]
    if [(c['id'],c['need']) for c in cases]!=expected:
        raise ValueError('Keep one acceptance check per requirement plus integration.')
    adapter=runpy.run_path(str(BASE/'implementation.py'))['exercise']
    outcomes=[]
    for case in cases:
        state='pending'
        if case['expected'] is not None:
            try:
                actual=adapter(case['need'],case['input'])
                state='pass' if json.dumps(actual,sort_keys=True,allow_nan=False)==json.dumps(
                    case['expected'],sort_keys=True,allow_nan=False) else 'fail'
            except NotImplementedError:
                pass
            except Exception as exc:
                state='error-'+type(exc).__name__
        outcomes.append(dict(test=case['id'],need=case['need'],status=state))
    return outcomes


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['verify','snapshot','test'])
    parser.add_argument('--return-note',action='store_true',help='Print a private discovery JSON on stdout')
    args=parser.parse_args()
    if args.return_note and args.action!='test':
        parser.error('Use --return-note only with test.')
    if args.action=='snapshot':
        print(json.dumps(inventory(BASE),indent=2))
        return 0
    if args.action=='verify':
        changes=verify()
        print(json.dumps(changes,indent=2))
        return int(any(changes.values()))
    results=test()
    if args.return_note:
        plan=read('experiment.json')
        digest=hashlib.sha256(json.dumps(inventory(BASE)['manifest'],sort_keys=True).encode()).hexdigest()
        note='Seed '+plan['id'][:16]+' adapter trial '+digest[:16]+'. '+', '.join(
            x['test']+' '+x['status'] for x in results)+'. Self-reported. See the project for fixtures.'
        if 'grove' in plan:
            note='Living Grove '+plan['grove']+'. '+note
        print(json.dumps(dict(schema='static.discovery/1',consumer='workbench',
                              refs=[plan['sources'][0]['ref']],note=note)))
    else:
        print(json.dumps(results,indent=2))
    if not results or any(r['status'] not in ('pass','pending') for r in results):
        return 1
    return 2 if any(r['status']=='pending' for r in results) else 0


if __name__=='__main__':
    sys.exit(main())
