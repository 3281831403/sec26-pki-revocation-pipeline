"""Intake for one pipe separated line per revocation entry: epoch, certificate serial, issuing authority, reason and a short note.

Intake is strict on purpose: every accepted line satisfies the same field
contract the reference checker uses, and every line that fails a check is
counted exactly once under a stable reason code.  Accepted records get a
contiguous id in acceptance order starting at zero, so the id of a record is
also its position in ``records``.

Each examined line costs one unit on the supplied meter.
"""

from __future__ import annotations

import re

from . import ENTITY_KEY, PHASES, RANK, Meter

DELIM = "|"
FIELDS = 5
EPOCH_MIN = 1600000000
EPOCH_MAX = 1900000000
BODY_MAX = 140

EPOCH_RE = re.compile(r"[0-9]{10}\Z")
ENTITY_RE = re.compile(r"[a-z][a-z0-9.-]{2,29}\Z")
EXTRA_RE = re.compile(r"[0-9A-F]{8,40}\Z")

# Canonical spelling of the controlled vocabularies; parsed substrings that
# match a vocabulary value are replaced by the shared constant so a large
# batch does not keep thousands of duplicate reason/issuer strings alive.
PHASE_CANON = {name: name for name in PHASES}
ISSUER_CANON = {}


def _issuer_canonical(value):
    if not ISSUER_CANON:
        # The eight well known authorities from the batch generator are the
        # only issuers the counted workloads use; anything else is kept as
        # parsed (and still must satisfy the grammar).
        for name in (
            "ca-root.example",
            "ca-issuing.example",
            "ca-partner.example",
            "ca-legacy.example",
            "ca-cloud.example",
            "ca-lab.example",
            "ca-bridge.example",
            "ca-archive.example",
        ):
            ISSUER_CANON[name] = name
    return ISSUER_CANON.get(value, value)


def normalise(text):
    """Collapse runs of whitespace inside a text field."""
    return " ".join(text.split())


def _classify(parts):
    """Validate the five raw segments.

    Returns ``(record_without_id, None)`` on success or ``(None, code)`` on
    rejection.  The checks mirror the batch reference parser exactly.
    """
    epoch_text, serial, issuer, reason, body = parts

    if not EPOCH_RE.match(epoch_text):
        return None, "bad_epoch"
    epoch = int(epoch_text)
    if not EPOCH_MIN <= epoch <= EPOCH_MAX:
        return None, "bad_epoch"

    if not EXTRA_RE.match(serial):
        return None, "bad_serial"

    if not ENTITY_RE.match(issuer):
        return None, "bad_issuer"

    if reason not in RANK:
        return None, "bad_reason"

    text = normalise(body)
    if not text or len(text) > BODY_MAX:
        return None, "bad_body"

    return (
        {
            "epoch": epoch,
            "serial": serial,
            ENTITY_KEY: _issuer_canonical(issuer),
            "reason": PHASE_CANON[reason],
            "body": text,
        },
        None,
    )


def parse_lines(lines, meter=None):
    """Split raw lines into records.

    Returns ``(records, reasons)``.  ``reasons`` maps a short code to the number
    of lines dropped for it; ids are assigned in acceptance order starting at 0.
    Every input line is charged one unit; every rejected line contributes
    exactly one to exactly one reason bucket.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {}
    for line in lines:
        meter.charge(1)
        if not isinstance(line, str):
            reasons["bad_fields"] = reasons.get("bad_fields", 0) + 1
            continue
        text = line.strip()
        parts = text.split(DELIM)
        if len(parts) != FIELDS:
            reasons["bad_fields"] = reasons.get("bad_fields", 0) + 1
            continue
        record, code = _classify(parts)
        if code is not None:
            reasons[code] = reasons.get(code, 0) + 1
            continue
        record["id"] = len(records)
        records.append(record)
    return records, reasons
