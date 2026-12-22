"""Reviewed adapter for the five fictional jukebox snippets. No audio or network access."""
from pathlib import Path
import tempfile


def search(titles, phrase):
    return [t for t in titles if phrase.casefold() in t.casefold()]


def offline_tracks(paths):
    return [p for p in paths if p.is_file()]


def resume(track_id, positions):
    return max(0, positions.get(track_id, 0))


def dedupe(ids):
    return list(dict.fromkeys(ids))


def rotation(ids, plays):
    return sorted(ids, key=lambda item: (plays.get(item, 0), item))


def available(sample):
    # Use only fixed, disposable local fixtures. The supplied identifiers are labels.
    with tempfile.TemporaryDirectory() as temp:
        items=[Path(temp)/name for name in ('A','B','C')]
        for path in items:
            path.touch()
        present={p.name for p in offline_tracks(items+[Path(temp)/'absent'])}
        return [i for i in sample['ids'] if i in present]


def exercise(need, sample):
    if need=='retrieval':
        return search(sample['titles'],sample['query'])
    if need=='local operation':
        return available(sample)
    if need=='duplicate control':
        return dedupe(sample['ids'])
    if need=='resuming work':
        return resume(sample['id'],sample['positions'])
    if need=='fair rotation':
        plays=dict(sample['plays'])
        result=[]
        for _ in sample['ids']:
            first=rotation(sample['ids'],plays)[0]
            result.append(first)
            plays[first]=plays.get(first,0)+1
        return result
    if need=='integration':
        found=search(sample['titles'].values(),sample['query'])
        ids=[i for i in dedupe(available(sample)) if sample['titles'][i] in found]
        first=rotation(ids,sample['plays'])[0]
        return dict(id=first,position=resume(first,sample['positions']),matches=len(ids))
    raise NotImplementedError(need)
