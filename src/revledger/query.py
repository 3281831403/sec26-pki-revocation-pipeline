"""Condition validation and hit assembly.

A condition carries an issuer, a reason floor, a starting epoch and a limit.
The contract is strict: the spec must be a mapping with exactly those four
keys, every value must have the documented type and vocabulary, and the limit
must lie in ``1..LIMIT_MAX``.  Anything else is refused by the entry point
before any index, cache or counter is touched.

Assembly walks the pre-sorted threshold view for the condition's
``(issuer, floor)`` pair.  The view is already ordered newest first with id
tie break and already restricted to reasons at or above the floor, so the walk
only inspects candidates in output order and stops once the limit is filled or
the epoch cursor passes the ``since`` boundary.

Every returned list and hit dictionary is a fresh copy; the cache keeps the
canonical values, so mutating a caller's result cannot affect later answers.
"""

from __future__ import annotations

from . import ENTITY_KEY, FLOOR_KEY, LIMIT_MAX, RANK, POSITIONAL, Meter
from .ingest import ENTITY_RE

_SPEC_KEYS = frozenset((ENTITY_KEY, FLOOR_KEY, "since", "limit"))


def validate(spec):
    """Return ``(ok, reason)`` for a condition."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if frozenset(spec) != _SPEC_KEYS:
        return False, "bad_keys"

    issuer = spec[ENTITY_KEY]
    if not isinstance(issuer, str) or ENTITY_RE.fullmatch(issuer) is None:
        return False, "bad_issuer"

    floor = spec[FLOOR_KEY]
    if not isinstance(floor, str) or floor not in RANK:
        return False, "bad_reason"

    since = spec["since"]
    if isinstance(since, bool) or not isinstance(since, int):
        return False, "bad_since"

    limit = spec["limit"]
    if isinstance(limit, bool) or not isinstance(limit, int):
        return False, "bad_limit"
    if limit < 1 or limit > LIMIT_MAX:
        return False, "bad_limit"

    return True, ""


def _copy_hits(hits):
    return [dict(hit) for hit in hits]


def run(index, cache, spec, meter=None):
    """Assemble the hits for an already validated condition."""
    meter = meter if meter is not None else Meter()
    entity = spec[ENTITY_KEY]
    floor_rank = RANK[spec[FLOOR_KEY]]
    since = spec["since"]
    limit = spec["limit"]

    key = (entity, spec[FLOOR_KEY], since, limit)
    cached = cache.get(key)
    if cached is not None:
        return _copy_hits(cached)

    view = index["floor_views"].get(entity, {}).get(floor_rank, ())
    hits = []
    for rid in view:
        meter.charge(1)
        record = index["records"][rid]
        if record["epoch"] < since:
            # The view is ordered by descending epoch; every later record is
            # at least as old, so no remaining item can pass the cursor.
            break
        hits.append({name: record[name] for name in POSITIONAL})
        if len(hits) >= limit:
            break

    cache.put(key, hits)
    return _copy_hits(hits)
