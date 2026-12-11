"""PKI revocation pipeline

Stages talk to each other through plain dicts.  The shapes below are part of
the public contract and must stay stable:

    Record = {"id": int, "epoch": int, "serial": str, "issuer": str, "reason": str, "body": str}
    Hit    = {"id": int, "epoch": int, "serial": str, "issuer": str, "reason": str}
    Spec   = {"issuer": str, "min_reason": str, "since": int, "limit": int}

缘由自轻到重为 unspecified、superseded、affiliationchanged、cessationofoperation、keycompromise、cacompromise；下界取该序列里的一个名字。 A condition limit stops at 50.

Work is accounted in abstract units.  Every stage charges a unit for each item
it touches.  When a caller supplies a meter the stage charges that one,
otherwise it charges a throw-away meter; that keeps the accounting free of
module level state and reproducible from run to run.
"""

__all__ = ["Meter", "__version__"]

__version__ = "rev-4"
VERSION = "rev-4"

PHASES = ('unspecified', 'superseded', 'affiliationchanged', 'cessationofoperation', 'keycompromise', 'cacompromise')
RANK = {name: position for position, name in enumerate(PHASES)}
PHASE_KEY = "reason"
ENTITY_KEY = "issuer"
FLOOR_KEY = "min_reason"
LIMIT_MAX = 50
POSITIONAL = ('id', 'epoch', 'serial', 'issuer', 'reason')


class Meter:
    """Accumulates abstract work units."""

    __slots__ = ("ops",)

    def __init__(self):
        self.ops = 0

    def charge(self, units=1):
        units = int(units)
        if units > 0:
            self.ops += units

    def reset(self):
        self.ops = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Meter(ops=%d)" % self.ops
