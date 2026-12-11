"""Run summary.

The summary is the flat, deterministic report operators and the replay check
compare against: exactly eleven keys, no wall-clock or random component.
``render`` serialises the same mapping both for pasted tickets and for the
byte-for-byte replay comparison, so two runs over the same batch always
produce identical text.
"""

from __future__ import annotations

import json

from . import ENTITY_KEY, PHASES, VERSION


def build(state):
    """Collect the eleven counters for a run."""
    stats = state["stats"]
    records = state["records"]
    cache = state["cache"]
    index_obj = state["index"]

    reason_counts = {name: 0 for name in PHASES}
    for record in records:
        reason = record["reason"]
        if reason in reason_counts:
            reason_counts[reason] += 1

    return {
        "version": VERSION,
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": dict(stats.get("reject_reasons", {})),
        "records": len(records),
        "requests": int(stats.get("requests", 0)),
        "hits": int(stats.get("hits", 0)),
        "cache_hits": int(cache.hits),
        "cache_misses": int(cache.misses),
        "issuers": len(index_obj.get("postings", {})),
        "top_reasons": {name: reason_counts[name] for name in PHASES},
    }


def render(report):
    """Render a summary as stable, pretty JSON text."""
    return json.dumps(report, indent=1, sort_keys=True, ensure_ascii=False)
