"""A local, selected-only crossing between Compost, Composer and Seed Factory."""
import json
from pathlib import Path

import circulation
import pollination
import seed_factory

SCHEMA = 'static.grove-brief/1'
LIMIT = 600
MAX_PACKET = 24000


def load(path):
    with Path(path).open('rb') as stream:
        raw = stream.read(MAX_PACKET + 1)
    if len(raw) > MAX_PACKET:
        raise ValueError('Living Grove packet is too large.')
    return json.loads(raw.decode('utf-8-sig'))


def brief(db, occurrence):
    from compost import SUSPECT

    ref = circulation.snapshot(db, occurrence)
    link = circulation.resolve(db, ref)
    body = db.execute('SELECT body FROM card WHERE id=?', (link['id'],)).fetchone()[0]
    if SUSPECT.search(body):
        raise ValueError('Check this card for possible secrets before exporting.')
    body = body.strip()
    data = dict(schema=SCHEMA, ref=ref, excerpt=body[:LIMIT], truncated=len(body)>LIMIT)
    return dict(data, id=pollination.fingerprint(data))


def match(db, packet):
    if not isinstance(packet, dict) or packet.get('schema') != SCHEMA:
        raise ValueError('Expected a Living Grove brief.')
    ref = packet.get('ref')
    circulation.receipt('workbench', [ref], 'Check original citation.')
    link = circulation.resolve(db, ref)
    if link is None:
        raise ValueError('Original citation does not resolve in this store.')
    if brief(db, link['occurrence']) != packet:
        raise ValueError('The handoff does not match the original excerpt. Make a new brief.')
    return link['occurrence']


def plant(db, root, packet, needs=None, expected=None, *, native=False):
    occurrence = match(db, packet)
    return seed_factory.build(db, root, occurrence, needs=needs, preview=expected is None,
                              expected=expected, native=native, grove=packet['id'])


def receive(db, packet, result):
    match(db, packet)
    if not isinstance(result, dict) or result.get('refs') != [packet['ref']]:
        raise ValueError('Trial citation must be the original Grove citation.')
    if (result.get('consumer') != 'workbench' or not isinstance(result.get('note'), str)
            or not result['note'].startswith('Living Grove '+packet['id']+'. Seed ')):
        raise ValueError('Expected a trial note from this Grove experiment.')
    return circulation.record(db, result)
