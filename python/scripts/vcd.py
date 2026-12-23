"""Small VCD reader: values that a rising clock edge samples.

``edges(path, names, scope)`` walks through a dump and yields, for every rising
edge of ``<bench>.clk``, the current values of the requested signals just before
the edge and the names that changed since the previous edge.  Unknown bits (x, z)
read as None.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path


def _value(token: str):
    bits = token[1:] if token[0] in "bB" else token
    return int(bits, 2) if set(bits) <= {"0", "1"} else None


def edges(path: Path, names: Iterable[str], scope: str) -> Iterator[tuple[dict[str, int | None], set[str]]]:
    """``scope`` is the path of the device under test, for example ``tb_core.dut``."""
    bench = scope.split(".")[0]
    wanted = {f"{scope}.{n}": n for n in names}
    ids: dict[str, list[str]] = {}
    clock = None
    stack: list[str] = []
    value: dict[str, int | None] = {n: None for n in wanted.values()}
    with open(path) as f:
        for line in f:
            tok = line.split()
            if not tok:
                continue
            if tok[0] == "$scope":
                stack.append(tok[2])
            elif tok[0] == "$upscope":
                stack.pop()
            elif tok[0] == "$var":
                full = ".".join([*stack, tok[4]])
                if full == f"{bench}.clk":
                    clock = tok[3]
                if full in wanted:
                    ids.setdefault(tok[3], []).append(wanted[full])
            elif tok[0] == "$enddefinitions":
                break
        missing = set(wanted.values()) - {n for v in ids.values() for n in v}
        if missing or clock is None:
            raise KeyError(f"not in {path}: {sorted(missing) or bench + '.clk'}")

        changed: set[str] = set()
        pending: list[tuple[str, int | None]] = []       # changes of the current time step
        clk, rising = None, False

        def apply():
            for code, v in pending:
                for n in ids[code]:
                    if value[n] != v:
                        value[n] = v
                        changed.add(n)
            pending.clear()

        for line in f:
            c = line[0]
            if c == "#":
                if rising:                               # sample before the changes of this step
                    yield value, changed
                    changed = set()
                    rising = False
                apply()
            elif c in "01xzXZ":
                code = line[1:].strip()
                if code == clock:
                    rising = c == "1" and clk == 0
                    clk = 1 if c == "1" else 0
                if code in ids:
                    pending.append((code, _value(c)))
            elif c in "bB":
                token, code = line.split()
                if code in ids:
                    pending.append((code, _value(token)))
        if rising:
            yield value, changed
