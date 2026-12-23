"""Synthetic generative-capacity experiment, not general synthesis."""
from cross_012 import sha256
from itertools import permutations
RULES={'bridge':('seed',),'lens':('seed',),'forge':('bridge','lens'),'compiler':('forge',),'replay':('compiler','lens'),'archive':('replay',),'side':('seed',)}
GOALS={'g1':('bridge',),'g2':('lens',),'g3':('forge',),'g4':('compiler',),'g5':('replay',),'g6':('archive',)}
def run(order,mode,budget=6):
    known={'seed'}; history=[]
    for step in range(budget):
        eligible=[x for x in order if x not in known and set(RULES[x])<=known]
        if mode=='accumulate': eligible=[x for x in eligible if set(RULES[x])<={'seed'}]
        if not eligible: break
        x=eligible[0]; known.add(x)
        history.append({'child':x,'parents':list(RULES[x]),'step':step+1})
    goals=sorted(g for g,p in GOALS.items() if set(p)<=known)
    return dict(goals=goals,history=history,attempt_budget=budget,constructed=len(history))
def experiment():
    rows=[]
    for order in permutations(RULES):
        a=run(order,'accumulate'); b=run(order,'cultivate')
        rows.append((len(a['goals']),len(b['goals'])))
    body=dict(schema='phi.bloom/1',basis='AUTHORED_DEPENDENCY_GRAPH',trials=len(rows),accumulation_goal_total=sum(a for a,b in rows),cultivation_goal_total=sum(b for a,b in rows),wins=sum(b>a for a,b in rows),ties=sum(b==a for a,b in rows),losses=sum(b<a for a,b in rows),rules=RULES,goals=GOALS,example=run(tuple(RULES),'cultivate'),authority='NONE',adoption='NONE')
    return dict(body,receipt_sha256=sha256(body))
if __name__=='__main__':
    import json
    r=experiment()
    assert r['trials']==5040
    assert r==experiment()
    assert run(tuple(RULES),'cultivate',0)['goals']==[]
    assert all(set(h['parents'])<=({'seed'}|{p['child'] for p in r['example']['history'][:i]}) for i,h in enumerate(r['example']['history']))
    print(json.dumps(r,indent=2))
