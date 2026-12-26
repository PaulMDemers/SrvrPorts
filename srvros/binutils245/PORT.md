# GNU Binutils 2.45.1 for native GCC 14

The x86-64 ELF profile supplies GNU as and GNU ld for the persistent
GCC SDK. The older [TinyCC bootstrap](../binutils/PORT.md) retains its own
assembler, linker, addr2line and demangler. Applications select the new
tools via the GCC launchers or use `/out/sdk/sdk/bin/gas` and
`/out/sdk/sdk/bin/gld` directly.

## Reproduce

Use the matched SrvrOS checkout on x86-64 Linux with GNU make, GCC,
Bison, Perl, QEMU and OVMF. Start with the output directory of a
[verified GCC 14 rebuild](../gcc14/PORT.md). Use a fresh directory for
each run.

```sh
curl -fLO https://ftp.gnu.org/gnu/binutils/binutils-2.45.1.tar.xz
tools/host-env.sh python3 -B tools/binutils245_smoke.py --kvm \
    path/to/srvros.img path/to/rebuild binutils-2.45.1.tar.xz .local/bfd245
```

The recipe checks the SHA-256 observed for the GNU release download,
`5fe101e6fe9d18fdec95962d81ed670fdee5f37e3f48f0bef87bddf862513aa5`.
No detached signature was verified. Keep the original archive and
the staged copies of the GNU license notices with your build materials.

[stage.py](stage.py) runs the release's configure scripts, header
generators and ELF emulation script on the host. The release generators
need a host BFD build. Only source and configuration files enter the
staged Binutils tree. [units](units) lists the selected translation
units. The SrvrOS profile disables unavailable host features, isolates
libiberty getopt names, uses bounded formatting for xvasprintf and
turns off stdio buffering on BFD output streams. The linker statistics
omit the start time and GAS uses a generic signal label.

The guest builds the 145 C units and a development heap with its
second-stage GCC, using the original Binutils tools to assemble and
link. It assembles a probe, links a relocatable object, then relinks and
runs GAS with the new linker. The resulting `work.exfat` can be used by
`tools/gcc_system_smoke.py` after the VM exits.

The profile targets static x86-64 ELF, relocatable links, and the
existing restricted module ABI. Use `-T` for final executable links.
Plugins, LTO, CTF, other targets, runtime dynamic linking and the full
GNU testsuite are outside this check.
