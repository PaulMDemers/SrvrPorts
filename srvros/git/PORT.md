# Git for SrvrOS projects

The offline bootstrap profile builds the upstream Git 1.8.2.3 command dispatcher and selected
builtins, including add, status, commit, diff, log, branch, checkout and
merge. Use `git help` to list the builtins. The smoke test supplies a local
identity and explicit commit messages, so it needs neither an editor nor a
configured home directory.

**Use only with small, trusted projects.** This historical release
predates years of Git fixes. It is a bootstrap tool for disposable development
volumes. Keep untrusted repositories, paths, configuration and hooks away
from it. The default profile omits clone, fetch, pull and push. The separate Git 2.56.1 HTTPS profile below adds them.
Automatic garbage collection, template installation, external command
lookup, alias expansion, optional system libraries, threads, translation
and DNS lookup for author identity are omitted. Use the ordinary two-head
recursive merge and explicit `-m` messages. Strategies requiring external
helpers, signing, hooks, submodules, interactive editors, modern repository
extensions and non-ASCII path handling are outside the tested profile.

## Sources

The unchanged [Git release tarball](https://www.kernel.org/pub/software/scm/git/git-1.8.2.3.tar.xz)
is vendored in `upstream/git`. Its SHA-256
`14bae5103524e10407307c18d4702762de46538c03cd8682edeb5b5ffb5265bd`
matches the [kernel.org checksum list](https://www.kernel.org/pub/software/scm/git/sha256sums.asc)
at import. No detached signature was checked. See `COPYING` for GPLv2
and individual source notices. The small C build avoids a dependency on
a guest configure shell or Perl. It uses the existing zlib gitlink
`da607da739fa6047df13e66a2af6b8bec7c2a498` and includes its LICENSE.

`stage.py` selects the library sources from Git's release Makefile. It
generates the command table, builds a reduced help list, and adapts a
disposable copy for the SDK. `config.h` enables Git's bundled portability
helpers, wildmatch, block-sha1 and rename-based object installation.
The build uses short batches of partial links and an indexed libz.a
assembled from C with the guest archiver.

## Verification

From the matched SrvrOS root on x86-64 Linux with the TinyCC SDK prepared,
a host compiler, Python 3 and system Git, run

```sh
python3 ports/srvros/git/test_host.py
python3 ports/srvros/git/stage.py build/phase-git/guest
```

The host test runs the command profile with host libc in an isolated
repository. It checks the staged file status, line diff, five-commit graph,
merged file contents, clean working tree and system Git fsck. It also builds
the target ELF with a private copy of the SDK, adding the same numeric
conversion helpers from TinyCC's libtcc1 as the guest bootstrap. It never
executes the target ELF. Both checks passed against the development tree
based on SrvrOS `ed685b4d` and SrvrPorts `d1868d11`.

On a disposable development volume with `/build/sdk/bootstrap/workcc`
and `/build/sdk/ar/ar` already built, enter the staged Git directory and run

```sh
sh build.sh
sh smoke.sh
```

Expect `git version 1.8.2.3.srvros`, `GIT_HISTORY_OK` and `GIT_MERGE_OK`.
The second script creates a new `git-smoke` directory, branch and merge.
Use a fresh directory for each run. Inspect the repository on the disposable
disk with system Git to check interoperability.

The developer-volume QEMU run passed the native compile and both smoke
markers through `/devkit/sdk/git/test.sh`, ending with `DEVKIT_GIT_OK`.
This test used the installed `/devkit/sdk/bin/cc` and `/fat/bin/ar`.


## Optional Smart HTTPS client

`python3 ports/srvros/git/stage.py DEST --https` stages the separate
[Git 2.56.1 release](https://www.kernel.org/pub/software/scm/git/git-2.56.1.tar.xz).
The SHA-256 of the vendored archive is
`f0b0bf89264b9bd2e1c640363e7529643989da76281600473c50745cd34a607f`,
checked against the kernel.org checksum list. The import was not
independently signature-verified. The release includes Git's GPLv2
COPYING and the SHA1DC MIT license. Staging runs the release's shell
scripts for its command, configuration and hook lists on the host.
`modern.py` adapts the dispatcher, pack builtins, portability headers,
progress reporting and author identity lookup. It retains SHA1DC,
Git's bundled regex implementation and the files ref backend.
External dispatch, templates and automatic maintenance are disabled.
`NO_CURL` excludes upstream standalone HTTP helpers. The four network
builtins link libcurl directly through `srvr-https.c`.

Build the [Mbed TLS](../mbedtls/PORT.md) and [libcurl](../curl/PORT.md) ports
in sibling directories named `mbedtls` and `curl`. The matched SrvrOS
checkout supplies `tools/devkit/https.py` and `tools/git_https_smoke.py`
to stage and exercise this profile with the developer compiler.

`srvr-https.c` handles Smart HTTP v0 discovery and the two POST services.
It uses libcurl's easy interface with peer and host validation, an explicit
PEM bundle, HTTPS-only URLs, and no redirects or proxies. Set
`GIT_SSL_CAINFO` to a trusted bundle or use `/devkit/sdk/certs.pem`.
Credentials in URLs are rejected. With no `SRVR_GIT_CREDENTIAL_FILE`
the client is anonymous. If set, this must name an absolute file with
exactly three LF-terminated printable ASCII lines containing the exact
HTTPS repository URL, username and token. The entire record must be
under 2048 bytes. A missing, malformed or mismatched file aborts the
request. Both discovery and pack transfers use libcurl Basic auth over
verified TLS. The client does not invoke external credential helpers,
save passwords, or accept a password on the command line. Use only a
temporary private credential mount inside a trusted, single-user VM.
See `docs/git-https.md` in the OS checkout for the token launcher.

The caller can give clone a new destination directory or let it derive
the name from the last URL component. Use an existing nonempty SHA-1
repository with an advertised default branch. In a normal fresh clone
the following commands use the origin remote.

```sh
git clone https://git.example.org/project.git
cd project
git fetch
git pull
git push
```

Fetch skips the pack transfer when the advertised tip is already local.
Otherwise fetch and pull make one upload-pack request with the selected
branch's previous `refs/remotes/origin/<branch>` commit as a single
`have`. An exact acknowledgement lets the server omit the history
reachable from that commit. The client never offers local branches.
It requests no thin packs and makes no extra negotiation rounds.
If the tracking commit is unavailable or the server sends `NAK`, the
response contains the full history. Fresh and pinned clones always
request the full history. Git runs its strict index-pack checks and keeps
the pack and index on disk. It updates the remote tracking ref and
FETCH_HEAD. Pull merges by fast-forward
only. Push requires an existing remote branch, a local descendant and
a successful unpack and ref report from the server. A single additional
flush after this report is accepted for GitHub. Any other trailing data
fails the push check. If confirmation fails, check the remote before
retrying since the server may already have updated the branch. Explicit forms
are `git fetch origin main`, `git pull --ff-only origin main` and
`git push origin main`. No force updates, shallow clones, tag discovery,
LFS, SSH, arbitrary refspecs or alternate remotes are provided. A failed
clone can leave its new directory behind.

### Full histories and pinned submodules

`git clone --revision=<40-hex-commit> URL DIRECTORY` requests the full
history reachable from a specific SHA-1 commit and leaves HEAD detached.
The server must permit that object request. Add `--no-checkout` to defer
materializing files. For a fresh clone, `git reset --hard -q HEAD` then
writes the working tree. This reset discards local edits. Symlinks are
checked out as files containing link text.

From the root of a superproject, `git submodule update --init PATH`
reads the gitlink and HTTPS URL from HEAD and starts the same Git binary
to clone that exact revision. The destination must be new or empty. This
creates an independent nested repository with its own .git directory.
Use one explicit path per invocation, repeating inside a submodule for
the next level. Existing checkouts, relative URLs, recursive enumeration
and automatic branch tracking are outside this command's scope. The
SrvrOS option `--directory=/out/ports` places the checkout on another
volume. It leaves the original gitlink directory empty. This option and
`--no-checkout` go before PATH. A credential scoped to the parent will
fail the URL check for a different submodule URL.

The client checks the upload-pack prelude and writes the pack to a
temporary file in the object store using an 8 MiB buffer and 64 KiB
appends. A partial or interrupted anonymous download can restart twice
on a fresh verified TLS connection, with all previous bytes discarded.
The client never retries a push. Git's strict index-pack pass reads
the file, checks its objects and trailer, rejects extra bytes and
publishes the verified pack and index. The pack window defaults are
8 MiB per window and 32 MiB total. Large regular checkouts stream
from Git's object reader into exclusive SrvrOS append streams. The
converted-buffer fallback also uses the stream API for large output.

There is no fixed HTTPS pack, object count or expanded-byte budget in
this profile. Available storage, Git's format constraints, the guest
address space and the kernel's shared 32,768-node VFS budget still
apply. Older exFAT kernels also impose 8,192 files per mount. Delta
reconstruction and some filters need memory proportional to object
size. Discovery, push bodies and push responses retain their 16 MiB
limit. Fetches may leave overlapping packs. Automatic repacking is
disabled. Use only trusted repositories and servers.

From the SrvrOS root run `python3 -B ports/srvros/git/test_fetch.py`
for a small Linux loopback test. It checks the upload-pack messages and
pack object counts, an up-to-date fetch, interrupted and rejected replies,
fast-forward and divergent pulls, and a rewritten remote that no longer
has the previous tip. An optional argument selects an already-built Linux
client from this profile.

Run `python3 tools/test_git_https.py` for the broader Linux
interoperability test with host libcurl, a temporary CA and a private
loopback Git server. It checks the local and server histories, failed
certificate checks, credential scope and format errors, a denied write,
single and double flushes, unexpected trailing data, a stale push,
interrupted transfers, two 65 MiB blobs in a pack over 128 MiB and an
older pinned submodule on two paths. The native smoke test uses the guest-compiled libraries and performs a reboot check.

### Native HTTPS validation

On 2026-12-22 the Q35 UEFI guest built Git 2.56.1, Mbed TLS and libcurl
with its own TinyCC, then passed a local authenticated Smart HTTP test
and reopened the checkout after reboot. The consolidated developer disk
also passed a live private GitHub test. GitHub denied anonymous access
and confirmed the guest's pushed commit, its parent and the changed file.

The indexed-pack build also cloned SrvrOS (85,169 objects), SrvrApps,
SrvrUI, SrvrPorts and three nested dependencies over anonymous GitHub
HTTPS. SrvrOS rebuilt a byte-identical bootable USB image in that
session using the matched self-hosting SDK and those checkouts.
See `docs/git-https.md` in the SrvrOS workspace for the pins, local
source adaptations and repeatable QEMU test.
This used SrvrOS `ed685b4dd9d28e80218e28a98715251a8b56b89a` and SrvrPorts
`d1868d11259b5c72c0c93de617ab3ff37a00906a` with local development changes.


The streaming build repeated the GitHub test with merged SrvrOS
`3f191f990`, SrvrApps `6815962` and SrvrPorts `9ee4162`. It downloaded
a 155,307,064-byte SrvrPorts pack and the guest verified the GCC,
GDB and Python checkout blob IDs. All 11,296 working files across
the seven repositories matched their committed blobs after shutdown.
The guest exported a complete 208 MiB image and it passed an offline
UEFI desktop boot in a separate VM.

## Rebuilding the network client as a source package

The self-hosted image already supplies Git over HTTPS. To make a separate
copy in the live package prefix, bootstrap the matching portkit and run
`srvrports install git` with a fresh volatile build volume. The recipe
uses the OS's native source preparation code with `SRVRPORTS_GIT` to
select Mbed TLS, curl, Git and the zlib inputs. The native preparer
checks the release digests and reuses the image build's source lists
and patches. The Git release includes symbolic links. The native selector
only stages the files used for compilation.

The new command goes to `/out/local/bin/git`. It uses the same system
trust bundle and existing credential handling as the live client. The
recipe checks initialization, staging and the index without a network.
Use the network tests separately for actual GitHub access. The Linux
cross-link check covered the trusted CA path and guest ABI. The
`GIT_LIVE_OK` marker requires execution in the guest.
