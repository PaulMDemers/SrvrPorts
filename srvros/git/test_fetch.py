"""Small Linux Smart HTTPS test for single-round fetch and pull."""
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from stage import HERE, stage

sys.path.insert(0, str(HERE.parents[2] / "tools"))
from devkit import git_fixture


class Backend:
    """Observe the fixture's real upload-pack exchanges before TLS framing."""
    PIPE = subprocess.PIPE
    DEVNULL = subprocess.DEVNULL

    def __init__(self):
        self.exchanges = []
        self.wrong_ack = False

    def run(self, command, **kwargs):
        result = subprocess.run(command, **kwargs)
        if (command == ["git", "http-backend"] and
                kwargs["env"]["CONTENT_TYPE"] == "application/x-git-upload-pack-request"):
            headers, data = result.stdout.split(b"\r\n\r\n", 1)
            prefix, pack = data.split(b"\n", 1)
            assert pack.startswith(b"PACK")
            self.exchanges.append((kwargs["input"], prefix, int.from_bytes(pack[8:12], "big")))
            if self.wrong_ack:
                result.stdout = headers + b"\r\n\r\n0031ACK " + b"0"*40 + b"\n" + pack
        return result

    def check(self, want, have=None, *, ack=False, copies=1):
        body = f"0032want {want}\n0000"
        if have:
            body += f"0032have {have}\n"
        body += "0009done\n"
        prefix = f"0031ACK {have}" if ack else "0008NAK"
        assert len(self.exchanges) == copies, self.exchanges
        for request, response, count in self.exchanges:
            assert request == body.encode(), request
            assert response == prefix.encode(), response
        self.exchanges.clear()
        return count


def exercise(root, client, remote, backend):
    cwd = root
    env = dict(remote.env, GIT_SSL_CAINFO=str(remote.ca))

    def git(*args, status=0):
        run = subprocess.run([client, *args], cwd=cwd, env=env, capture_output=True,
                             timeout=30, text=True)
        assert run.returncode == status, (args, run.returncode, run.stdout, run.stderr)
        return run.stdout.strip()

    backend.wrong_ack = True
    git("clone", remote.url, "unsolicited", status=128)
    backend.check(remote.first)
    backend.wrong_ack = False
    git("clone", remote.url, "checkout")
    assert backend.check(remote.first) == 3
    cwd = root / "checkout"
    git("fetch")
    assert not backend.exchanges
    assert (cwd / ".git/FETCH_HEAD").read_text().startswith(remote.first + "\t")

    updated = remote.advance("two", "second")
    backend.wrong_ack = True
    git("fetch", status=128)
    backend.check(updated, remote.first, ack=True)
    assert git("rev-parse", "origin/main") == remote.first
    assert not list((cwd / ".git/objects/pack").glob("tmp_pack_*"))
    backend.wrong_ack = False
    remote.interrupt_packs = 1
    git("fetch", "origin")
    # Only the new commit, tree and blob should be sent, even on retry.
    assert backend.check(updated, remote.first, ack=True, copies=2) == 3
    assert git("rev-parse", "origin/main") == updated
    assert git("rev-parse", "HEAD") == remote.first
    git("pull", "--ff-only")
    assert not backend.exchanges and git("rev-parse", "HEAD") == updated

    ahead = remote.advance("three", "third")
    git("pull")
    assert backend.check(ahead, updated, ack=True) == 3
    assert (cwd / "three").read_text() == "third\n"

    # A local-only commit must not be advertised or replaced by pull.
    (cwd / "local").write_text("private work\n")
    git("add", "local")
    git("commit", "-m", "local")
    local = git("rev-parse", "HEAD")
    other = remote.advance("four", "fourth")
    git("pull", "origin", "main", status=128)
    assert backend.check(other, ahead, ack=True) == 3
    assert git("rev-parse", "origin/main") == other
    assert git("rev-parse", "HEAD") == local
    assert (cwd / "local").read_text() == "private work\n"

    # Simulate a remote replacing its history and pruning the previous tip.
    remote.git("update-ref", "refs/heads/main", remote.first, other)
    remote.git("reflog", "expire", "--expire=now", "--all")
    remote.git("prune", "--expire=now")
    rewritten = remote.advance("replacement", "new history")
    git("fetch", "origin", "main")
    assert backend.check(rewritten, other) == 6
    assert git("rev-parse", "origin/main") == rewritten
    assert git("rev-parse", "HEAD") == local

    # First fetch of another branch has no matching tracking tip.
    topic = remote.advance("topic", "topic branch")
    remote.git("update-ref", "refs/heads/topic", topic)
    remote.git("update-ref", "refs/heads/main", rewritten, topic)
    git("fetch", "origin", "topic")
    assert backend.check(topic) == 9
    assert git("rev-parse", "origin/topic") == topic
    assert git("rev-parse", "origin/main") == rewritten
    subprocess.run(["git", "fsck", "--strict", "--full"], cwd=cwd, env=env, check=True)
    print("GIT_INCREMENTAL_FETCH_OK")


def build(root):
    source = root / "git"
    stage(source, https=True)
    subprocess.run([sys.executable, "-B", HERE.parent / "curl/stage.py", root / "curl"], check=True)
    units = [name + ".c" for name in (source / "sources").read_text().splitlines()]
    subprocess.run(["cc", "-std=gnu99", "-fcommon", "-I.", "-Izlib", "-I../curl/include",
                    "-o", "git", *units, "-Wl,-l:libcurl.so.4"], cwd=source, check=True)
    return source / "git"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        client = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else build(root)
        backend = Backend()
        with patch.object(git_fixture, "subprocess", backend), git_fixture.fixture("127.0.0.1") as remote:
            exercise(root, client, remote, backend)
