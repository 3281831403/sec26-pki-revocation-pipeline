"""Intake for one pipe separated line per revocation entry: epoch, certificate serial, issuing authority, reason and a short note.

The collector already drops the obvious junk upstream, so intake stays
forgiving: a line with enough segments is kept, a numeric field that does not
parse becomes zero, and the text is stored as it arrived.  Downstream stages
are written against the documented segments and are expected to cope.

Each examined line costs one unit.
"""

from __future__ import annotations

import re

from . import ENTITY_KEY, Meter, PHASES

DELIM = "|"
FIELDS = 5
EPOCH_MIN = 1600000000
EPOCH_MAX = 1900000000
BODY_MAX = 140
EXTRA_MIN = 0
EXTRA_MAX = 0

EPOCH_RE = re.compile(r"[0-9]{10}\Z")
ENTITY_RE = re.compile(r"[a-z][a-z0-9.-]{2,29}")
EXTRA_RE = re.compile(r"[0-9A-F]{8,40}")


def normalise(text):
    """Collapse runs of whitespace inside a text field."""
    return " ".join(text.split())


def _record(parts):
    """Turn one split line into a record, or into a reason code."""
    epoch_text, serial, issuer, reason, body = parts
    try:
        epoch = int(epoch_text)
    except ValueError:
        epoch = 0
    return (
        {
            "epoch": epoch,
            "serial": serial,
            "issuer": issuer,
            "reason": reason,
            "body": body,
        },
        None,
    )


def parse_lines(lines, meter=None):
    """Split raw lines into records.

    Returns ``(records, reasons)``.  ``reasons`` maps a short code to the number
    of lines dropped for it; ids are assigned in acceptance order starting at 0.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {}
    for line in lines:
        meter.charge(1)
        text = line.strip() if isinstance(line, str) else ""
        parts = text.split(DELIM)
        if len(parts) < FIELDS:
            reasons["bad_fields"] = reasons.get("bad_fields", 0) + 1
            continue
        fields, _reason = _record(parts[:FIELDS])
        fields["id"] = len(records)
        records.append(fields)
    return records, reasons
