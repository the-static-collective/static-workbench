"""Bounded projection of a native GRAFT replay into the finite action model."""
import json,sys,hashlib
from field_014 import field
from cross_012 import sha256
def cultivate(receipt):
    r=receipt['result']; s=r['selected']
    if receipt['schema']!='phi.graft-witness/1' or receipt['source_commit']!='5023b594b0daa4f0328d01643a7f258b71f60bb9' or r['status']!='HELD_GENERATED_OPERATOR_FAMILY' or s['guard_contract']!=['broken','permits'] or s['add_relation']!='inspected' or hashlib.sha256(s['source'].encode()).hexdigest()!=s['source_sha256'] or r['auto_install'] or r['external_actions']!=0:
        raise ValueError('unsupported synthesis witness')
    w=dict(initial=['broken'],goal=['inspected'],actions=[],cash=0,stock={},obligations=[],permits=['local'],horizon=10)
    a=dict(id='graft-inspect',permit='synthetic-consent',cost=0,need=['broken'],give=['inspected'],stock={},duration=1,latest=10)
    edits=[dict(id='construct',kind='capability',action=a),dict(id='consent',kind='authority',permit='synthetic-consent')]
    baseline=field(w,[],[])
    after=field(w,[],edits)
    assert not baseline['frontier']
    assert len(after['frontier'])==1 and after['frontier'][0]['edits']==['consent','construct']
    assert not field(w,[],edits[:1])['frontier']
    assert not field(w,[],edits[1:])['frontier']
    body=dict(schema='phi.cultivation/1',source=sha256(receipt),generated_source=s['source_sha256'],projection='AUTHORED_SINGLE_TARGET_GUARD_ABSTRACTION',baseline=baseline,after=after,authority='NONE',adoption='NONE')
    return dict(body,receipt_sha256=sha256(body))
if __name__=='__main__':
    with open(sys.argv[1]) as f: r=json.load(f)
    result=cultivate(r)
    assert result==cultivate(r)
    print(json.dumps(result,indent=2))
