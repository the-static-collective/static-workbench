"""PHI GENESIS 012: reachability under a specific world cut.

The independent finite-state BFS never imports Notary. The optional cross()
compares that oracle to original recovered Notary and the full certificate verifier.
"""
import copy
import hashlib
import json
from collections import deque

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()

def sha256(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def reachable(world):
    """Independent finite monotonic-state BFS. Refuse unsupported resources."""
    if len(world['actions']) > 16 or world['stock'] or world['obligations']:
        raise ValueError('outside independent oracle scope')
    if any(a['stock'] for a in world['actions']):
        raise ValueError('stock effects outside oracle scope')
    goal = frozenset(world['goal'])
    frontier = deque([(frozenset(world['initial']), frozenset(), world['cash'], 0, ())])
    seen = set()
    while frontier:
        values, used, cash, time, path = frontier.popleft()
        if goal <= values:
            return {'reachable': True, 'witness': list(path)}
        key = (values, used, cash, time)
        if key in seen:
            continue
        seen.add(key)
        for action in sorted(world['actions'], key=lambda x: x['id']):
            if (action['id'] in used or action['permit'] not in world['permits']
                or not set(action['need']) <= values or cash < action['cost']):
                continue
            if time + action['duration'] > world['horizon'] or time > action['latest']:
                continue
            frontier.append((values | set(action['give']), used | {action['id']},
                             cash - action['cost'], time + action['duration'],
                             path + (action['id'],)))
    return {'reachable': False, 'witness': None}

def worlds(a, f):
    base = f('closed-at-this-cut',
             [a('sealed', need=('absent',), give=('done',), cost=0)], cash=0)
    irrelevant = copy.deepcopy(base)
    irrelevant['id'] = 'irrelevant-capability'
    irrelevant['actions'].append(a('side', need=('absent',), give=('side',), cost=0))
    bypass = copy.deepcopy(irrelevant)
    bypass['id'] = 'bypass-available'
    bypass['actions'].append(a('bypass', give=('done',), cost=0))
    restored = copy.deepcopy(irrelevant)
    restored['id'] = 'bypass-withdrawn'
    external = copy.deepcopy(bypass)
    external['id'] = 'authorized-external'
    external['actions'][-1]['permit'] = 'external'
    external['permits'].append('external')
    revoked = copy.deepcopy(external)
    revoked['id'] = 'revoked-external'
    revoked['permits'].remove('external')
    reauthorized = copy.deepcopy(external)
    reauthorized['id'] = 'restored-external'
    return [base, irrelevant, bypass, restored, external, revoked, reauthorized]

def cross(a, f, Notary, start, full):
    instance = Notary()
    certificate = {'kind': 'unreachable', 'target': 'done', 'closed': []}
    names = ['initial-cut', 'irrelevant-addition', 'bypass', 'restoration',
             'authorized-external', 'permission-revocation', 'permission-restoration']
    expected = [False, False, True, False, True, False, True]
    records = []
    previous = None
    prev_invalidations = None
    for name, world, claim in zip(names, worlds(a, f), expected):
        independent = reachable(world)
        state = start(world)
        notarized = instance.verify(world, state, certificate)
        baseline = full(world, state, certificate)
        if independent['reachable'] != claim:
            raise AssertionError('independent oracle disagrees with authored expectation: ' + name)
        if notarized == independent['reachable'] or baseline != notarized:
            raise AssertionError('stale or inconsistent certificate: ' + name)
        if name in ('permission-revocation', 'permission-restoration'):
            if instance.stats['invalidated'] != prev_invalidations:
                raise AssertionError('permission-only transition invalidated action structure')
        prev_invalidations = instance.stats['invalidated']
        records.append({'cut': name, 'world_sha256': sha256(world),
                        'independent_reachable': independent['reachable'],
                        'witness': independent['witness'],
                        'certificate_accepted': notarized,
                        'full_verifier_accepted': baseline,
                        'changed_from_prior_cut':
                            previous is not None and sha256(previous) != sha256(world),
                        'notary_invalidations_total': instance.stats['invalidated']})
        previous = world
    body = {'schema': 'phi.cross/1',
            'classification': 'REACHABILITY_AT_WORLD_CUT',
            'claims': records,
            'notary_stats': dict(instance.stats),
            'oracle': 'INDEPENDENT_FINITE_BFS',
            'scope': 'finite monotonic actions; no stock, obligations or external effects',
            'notary_source': 'SUPPLIED_RECOVERED_SOURCE',
            'authority': 'NONE', 'adoption': 'NONE'}
    body['receipt_sha256'] = sha256(body)
    return body

if __name__ == '__main__':
    import pathlib
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent /
                           'parent-archaeologist/parent-appraiser/parent-economist'))
    from holdout_generator import a, f
    from notary import Notary, FULL_CERT, C
    print(json.dumps(cross(a, f, Notary, C.start, FULL_CERT),
                     sort_keys=True, indent=2))
