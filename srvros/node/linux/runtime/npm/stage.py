"""Adapt a private copy of the bundled npm 11 CLI for the SrvrOS SDK."""
from pathlib import Path
import sys


def adapt(npm):
    # npm-install-checks normally identifies libc only for Linux. Recognize
    # the SDK's own ABI for optional packages, preserving --libc overrides.
    env = npm / "node_modules/npm-install-checks/lib/current-env.js"
    text = env.read_text()
    anchor = "function libc (osName) {"
    if text.count(anchor) != 1:
        raise ValueError("unexpected npm-install-checks platform detector")
    env.write_text(text.replace(anchor, anchor + "\n  if (osName === 'srvros') return 'srvros'"))
    # Arborist otherwise starts every tar extraction at once. Leave room
    # in the guest file tables for simultaneous readers, writers and logs.
    reify = npm / "node_modules/@npmcli/arborist/lib/arborist/reify.js"
    text = reify.read_text()
    for old, new in (
        ("unpacks.push(this[_reifyNode](node))", "unpacks.push(() => this[_reifyNode](node))"),
        ("promiseAllRejectLate(unpacks)", "promiseCallLimit(unpacks, { limit: 4, rejectLate: true })"),
    ):
        if text.count(old) != 1:
            raise ValueError("unexpected Arborist extraction loop")
        text = text.replace(old, new)
    reify.write_text(text)
    # Several concurrent cold TLS connections can reset during a guest
    # install. Set an npm builtin default so project and user settings win.
    with (npm / "npmrc").open("a") as config:
        config.write("\nmaxsockets=2\n")


if __name__ == "__main__":
    adapt(Path(sys.argv[1]))
