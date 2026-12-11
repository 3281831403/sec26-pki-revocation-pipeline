"""Lookup structures over accepted records.

Postings are filed under issuer.  For every ``(issuer, reason_floor)`` pair a
pre-sorted id view is kept: it contains exactly the records whose reason rank
is at or above the floor, ordered newest first with id as the tie break.  A
condition therefore walks only the few items it can actually emit instead of
scanning the whole corpus and sorting everything on every call.

Serialisation is a compact, deterministic columnar JSON envelope: no clock, no
randomness and no map iteration surprises, so two exports of the same batch
are byte identical and ``serialize(deserialize(data)) == data``.

One unit is charged per record filed when a meter is supplied.
"""

from __future__ import annotations

import json

from . import ENTITY_KEY, PHASES, PHASE_KEY, RANK, Meter

_MAGIC = "REV4"
_FORMAT = 2


def rank_of(name):
    """Numeric rank for a reason name; unknown names sort with the lowest one."""
    return RANK.get(name, 0)


def build(records, meter=None):
    """Build the lookup structures; one unit is charged per record filed."""
    meter = meter if meter is not None else Meter()

    postings = {}
    ranks = [0] * len(records)
    for record in records:
        meter.charge(1)
        rid = record["id"]
        ranks[rid] = RANK[record[PHASE_KEY]]
        postings.setdefault(record[ENTITY_KEY], []).append(rid)

    # Exact-rank buckets (kept for inspection / compatibility).
    by_floor = {rank: [] for rank in range(len(PHASES))}
    for rid, rank in enumerate(ranks):
        by_floor[rank].append(rid)

    # Pre-sorted threshold views: floor_views[issuer][floor_rank] is the
    # answer-candidate sequence for a floor question, already in the exact
    # order the reference checker produces after sort + limit.
    floor_views = {}
    for issuer, ids in postings.items():
        ordered = sorted(ids, key=lambda rid: (-records[rid]["epoch"], rid))
        views = {}
        for floor_rank in range(len(PHASES)):
            views[floor_rank] = [rid for rid in ordered if ranks[rid] >= floor_rank]
        floor_views[issuer] = views

    return {
        "records": records,
        "postings": postings,
        "ranks": ranks,
        "by_floor": by_floor,
        "floor_views": floor_views,
        "vocab": sorted(postings),
    }


def _encode(index):
    """Canonical columnar payload for :func:`serialize`."""
    records = index["records"]
    issuers = sorted({record[ENTITY_KEY] for record in records})
    issuer_code = {name: i for i, name in enumerate(issuers)}
    rows = [
        [
            record["epoch"],
            record["serial"],
            issuer_code[record[ENTITY_KEY]],
            RANK[record[PHASE_KEY]],
        ]
        for record in records
    ]
    return {
        "m": _MAGIC,
        "v": _FORMAT,
        "issuers": issuers,
        "phases": list(PHASES),
        "rows": rows,
    }


def serialize(index):
    """Write the lookup structures out as deterministic bytes."""
    payload = _encode(index)
    return json.dumps(
        payload,
        separators=(",", ":"),
        ensure_ascii=False,
        sort_keys=True,
    ).encode("utf-8")


def deserialize(data):
    """Rebuild lookup structures from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if not isinstance(payload, dict) or payload.get("m") != _MAGIC:
        raise ValueError("unknown payload")
    issuers = payload.get("issuers")
    phases = payload.get("phases") or list(PHASES)
    if not isinstance(issuers, list) or len(phases) != len(PHASES):
        raise ValueError("malformed payload")
    records = []
    for rid, row in enumerate(payload.get("rows", [])):
        epoch, serial, issuer_idx, reason_rank = row
        records.append(
            {
                "id": rid,
                "epoch": int(epoch),
                "serial": serial,
                ENTITY_KEY: issuers[int(issuer_idx)],
                PHASE_KEY: phases[int(reason_rank)],
            }
        )
    return build(records)
