# Developing SrvrPorts

SrvrPorts owns upstream source pins, vendored snapshots and adaptations under
`srvros/`. [SrvrOS](https://github.com/PaulMDemers/SrvrOS) owns the SDK, system
image, and most build and guest tests. Use a recursive SrvrOS checkout for port
work so the port builds against the intended headers and runtime.

```sh
git clone --recurse-submodules https://github.com/PaulMDemers/SrvrOS.git
cd SrvrOS
git submodule status --recursive
git -C ports switch -c codex/my-port-change
make check-host
```

Use the OS gitlink as the integration baseline. For a standalone SrvrPorts
branch, verify its relationship to `git ls-tree HEAD ports` in SrvrOS before
selecting it in the submodule. Device pins can diverge from SrvrPorts main.

## Trace a port

1. Read the port's `srvros/<name>/PORT.md` and adjacent `build.mk` where
   present. They describe the target, source provenance, SDK dependencies,
   guest commands and acceptance gaps. Check `upstream/` and `.gitmodules`
   for the actual source snapshot or gitlink.
2. Keep SrvrOS glue in `srvros/` and generated source under the OS checkout's
   `build/` tree. Preserve upstream checksums, pins, notices and licenses.
   Put generic libc, syscall or loader corrections in SrvrOS. Consult its
   [supported POSIX profile](https://github.com/PaulMDemers/SrvrOS/blob/main/docs/posix-supported-profile.md)
   before relying on a compatibility API.
3. For a new source import or pin update, record the upstream version and
   identity, method of verification, local patches, and exact host and
   guest checks. Use separate evidence for build success, guest behavior
   and native hardware acceptance.

## Build and verify

Run port targets from the SrvrOS root. The awk port provides a representative
focused build and its guest test exercises the disposable image.

```sh
tools/host-env.sh make -j2 all test-awk-port build/tests/exfat-driver
tools/host-env.sh python3 tools/awk_smoke.py
```

Substitute the affected port's targets and fixtures from its manifest and the
[OS port guide](https://github.com/PaulMDemers/SrvrOS/blob/main/docs/ports.md).
For a larger out-of-tree consumer, `make srvros-sysroot` exports the SDK under
`build/sysroot/srvros`. On Apple Silicon, use the OS
[macOS build wrapper](https://github.com/PaulMDemers/SrvrOS/blob/main/docs/macos-development.md)
and the port's documented host dependencies.

Check the advertised guest behavior and refusal paths. When the port writes
data, verify the result from the disposable guest disk. Publish the port commit
before proposing an OS gitlink update. Record the tested OS and port revisions,
nested upstream pins and remaining limits.
