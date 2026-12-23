from copy import deepcopy
from itertools import combinations
from cross_012 import reachable,sha256
AXES=('capability','resource','knowledge','composition','authority','irreversibility')
def dominates(a,b):
    return all(x<=y for x,y in zip(a,b)) and any(x<y for x,y in zip(a,b))
def field(world,known,edits):
    if len(edits)>10 or len({e['id'] for e in edits})!=len(edits): raise ValueError('catalog')
    rows=[]
    for n in range(len(edits)+1):
        for group in combinations(sorted(edits,key=lambda e:e['id']),n):
            w=deepcopy(world); k=set(known); costs=[0]*len(AXES)
            for e in group:
                kind=e['kind']; costs[AXES.index(kind)]+=1
                if kind=='knowledge':
                    if e['action_id'] not in {a['id'] for a in w['actions']}: raise ValueError('not existing')
                    k.add(e['action_id'])
                elif kind=='capability':
                    if e['action']['id'] in {a['id'] for a in w['actions']}: raise ValueError('duplicate')
                    w['actions'].append(deepcopy(e['action'])); k.add(e['action']['id'])
                elif kind=='resource': w['cash']+=e['cash']
                elif kind=='authority': w['permits'].append(e['permit'])
                else: raise ValueError('unsupported edit')
            visible=deepcopy(w); visible['actions']=[a for a in w['actions'] if a['id'] in k]
            result=reachable(visible)
            if result['reachable']:
                rows.append(dict(edits=[e['id'] for e in group],cost=costs,world=sha256(w),knowledge=sorted(k),witness=result['witness']))
    body=dict(schema='phi.field/1',axes=AXES,source=sha256(world),frontier=[r for r in rows if not any(dominates(s['cost'],r['cost']) for s in rows)],authority='NONE',adoption='NONE')
    return dict(body,receipt_sha256=sha256(body))
if __name__=='__main__':
    import json
    def a(id,permit='local',cost=0): return dict(id=id,permit=permit,cost=cost,need=[],give=['done'],stock={},duration=1,latest=10)
    w=dict(initial=[],goal=['done'],actions=[a('hidden'),a('paid',cost=2),a('external','external')],cash=0,stock={},obligations=[],permits=['local'],horizon=10)
    edits=[dict(id='discover',kind='knowledge',action_id='hidden'),dict(id='fund',kind='resource',cash=2),dict(id='grant',kind='authority',permit='external'),dict(id='new',kind='capability',action=a('new'))]
    r=field(w,['paid','external'],edits)
    assert len(r['frontier'])==4
    assert next(x for x in r['frontier'] if x['edits']==['discover'])['world']==sha256(w)
    assert r==field(w,['paid','external'],edits)
    print(json.dumps(r,indent=2))
