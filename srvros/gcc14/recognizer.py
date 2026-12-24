"""Split genrecog's output between whole functions for the seed compiler."""
from pathlib import Path

PARTS = 8


def split():
    source = Path("insn-recog.cc").read_bytes()
    nl = bytes([10])
    start = source.index(nl + b"static int" + nl) + 1
    header = bytearray(source[:start])
    end = nl + b"}" + nl
    bodies = source[start:].split(end)
    if bodies.pop().strip() or len(bodies) < PARTS:
        raise ValueError("incomplete genrecog output")
    parts = [bytearray() for i in range(PARTS)]
    for body in bodies:
        body = body.lstrip().removeprefix(b"static ")
        signature, code = body.split(nl + b"{" + nl, 1)
        if not signature.startswith((b"int" + nl, b"rtx_insn *" + nl)):
            raise ValueError("unexpected genrecog function")
        header.extend(signature + b";" + nl)
        part = min(parts, key=len)
        part.extend(body + end)
    Path("recognizer.h").write_bytes(header)
    for i, part in enumerate(parts):
        dest = Path("recognizer-" + str(i) + ".cc")
        dest.write_bytes(b'#include "recognizer.h"\n' + part)


if __name__ == "__main__":
    split()
