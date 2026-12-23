"""Enumerate minimal counterfactual transformations, never apply effects."""
from itertools import combinations
from copy import deepcopy
from cross_012 import reachable, sha256

def search(world, edits):
    if len(edits)>10 or len({e['id'] for e in edits})!=len(edits):
        raise ValueError('bounded unique edit catalog required')
    def apply(w,e):
        kind=e['kind']
        if kind=='capability':
            if any(a['id']==e['action']['id'] for a in w['actions']):
                raise ValueError('duplicate action')
            w['actions'].append(deepcopy(e['action']))
        elif kind=='resource':
            if type(e['cash']) is not int or e['cash']<0: raise ValueError('cash')
            w['cash']+=e['cash']
        elif kind=='authority':
            if e['permit'] not in w['permits']: w['permits'].append(e['permit'])
        else: raise ValueError('unknown edit')
    results=[]
    for n in range(len(edits)+1):
        for subset in combinations(sorted(edits,key=lambda e:e['id']),n):
            candidate=deepcopy(world)
            for e in subset: apply(candidate,e)
            outcome=reachable(candidate)
            if outcome['reachable']:
                results.append({'edits':[e['id'] for e in subset],
                    'dimensions':sorted({e['kind'] for e in subset}),
                    'world_sha256':sha256(candidate),'witness':outcome['witness'],
                    'permission_required':any(e['kind']=='authority' for e in subset)})
        if results: break
    body={'schema':'phi.metamorphosis/1','source_world':sha256(world),
          'catalog':sha256(edits),'minimum_edit_count':n if results else None,
          'candidates':results,'scope':'finite declared edit catalog; unit edit costs',
          'authority':'NONE','adoption':'NONE'}
    return dict(body,receipt_sha256=sha256(body))

if __name__=='__main__':
    import json
    def action(id,permit='local',cost=0):
        return dict(id=id,permit=permit,cost=cost,need=[],give=['done'],stock={},duration=1,latest=10)
    world=dict(initial=[],goal=['done'],actions=[action('paid',cost=2),action('external','external')],cash=0,stock={},obligations=[],permits=['local'],horizon=10)
    edits=[dict(id='fund',kind='resource',cash=2),dict(id='grant',kind='authority',permit='external'),dict(id='new',kind='capability',action=action('new'))]
    before=sha256(world)
    result=search(world,edits)
    assert result['minimum_edit_count']==1 and len(result['candidates'])==3
    assert search(world,[])['minimum_edit_count'] is None
    assert sha256(world)==before
    assert result==search(world,edits)
    assert sum(c['permission_required'] for c in result['candidates'])==1
    print(json.dumps(result,indent=2))
