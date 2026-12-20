"""Run: node experiments/y-encounter-001.cjs | python experiments/y-encounter-002.py /path/to/Dogram/dogram/probe_partition_refinement.py"""
import hashlib
import importlib.util
import itertools
import json
import sys
from dataclasses import asdict
from pathlib import Path

PIN = 'c201ce28ff7bb18a28496c0a2eefe2f9451526cc'


def run(source, previous):
    data = source.read_bytes()
    blob = hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()
    if blob != PIN:
        raise ValueError('Dogram source differs from pinned Git blob')
    spec = importlib.util.spec_from_file_location('pinned_dogram_probe', source)
    native = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = native
    spec.loader.exec_module(native)
    # Use the first two confirmations, before the deliberately injected conflict.
    prior = [r for r in previous['receipts'] if r['id'] in ('synthetic-0', 'synthetic-1')]
    assert len(prior) == 2 and all(r['kind'] == 'synthetic' for r in prior)
    learned = {r['context']: r['selected'] for r in prior}
    assert set(learned) == {'one collection', 'two collections'}
    assert set(learned.values()) == {'duplicates', 'compare'}
    # Cross availability independently of intention; wording is a nuisance variable.
    rows = [dict(id=f'{n}-{intent}-{word}', count=n, relation=intent, wording=word,
                 expected=intent, old=learned['one collection' if n == 1 else 'two collections'],
                 ready=(intent == 'duplicates' or n == 2))
            for n, intent, word in itertools.product((1, 2), ('duplicates', 'compare'), ('show', 'check'))]
    states = tuple(r['id'] for r in rows)
    def values(key):
        return tuple(r[key] for r in rows)
    probes = {'words': values('wording'), 'available_collections': values('count'),
              'desired_relation': values('relation'),
              'relation_and_availability': tuple(zip(values('relation'), values('count')))}
    # The actual native kernel must distinguish the original collision.
    receipt = native.analyze_probe_family(states, probes, ('1-duplicates-show', '1-compare-show'))
    assert receipt.minimal_separators == ('desired_relation',)
    intent = values('expected')
    ready = values('ready')
    assert native.factorization_map(probes['available_collections'], intent) is None
    assert native.factorization_map(probes['desired_relation'], intent) is not None
    assert native.factorization_map(probes['desired_relation'], ready) is None
    assert native.factorization_map(probes['relation_and_availability'], ready) is not None
    matched = sum(r['old'] == r['expected'] for r in rows)
    assert matched == 4
    return {'source_blob': blob, 'prior_receipt_ids': [r['id'] for r in prior],
            'fixture': rows, 'old_rule_correct': matched, 'total': len(rows),
            'minimal_question': receipt.minimal_separators, 'native_receipt': asdict(receipt),
            'intent_requires_availability': False, 'readiness_requires_joint_probe_in_family': True,
            'execution_authorized': False,
            'limitation': 'Synthetic factorial counterexample; desired relation is supplied, not inferred from language. Readiness is a simplified fixture, not a runtime permission check.'}


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]), json.load(sys.stdin)), indent=2))
