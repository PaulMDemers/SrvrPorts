# SrvrOS ELF utilities

These are original MIT-licensed utilities for the static x86-64 development
environment, with a compatible subset of binutils command lines. They are
independent of GNU binutils and BFD. The optional disassembler uses NASM
2.10.09's decoder and instruction tables. The build stages GNU libc's ELF
declarations via TinyCC 0.9.27 (LGPL, see COPYING) and the NASM sources
(BSD, see LICENSE) from the two vendored archives already used by the native
compiler and bootloader. `stage.py` checks both SHA-256 pins before use.
Staging gives NASM’s large instruction initializer its explicit element count
to avoid exhausting TinyCC’s bounded heap. Only the disassembler build needs the adjacent staged NASM directory.

From the matched OS root run `python3 ports/srvros/elftools/stage.py DEST`.
From DEST inside SrvrOS, build with:

```sh
cc -o elftools elftools.c
cc -DHAVE_CONFIG_H -I../nasm -c -o insnsd.o insnsd.c
cc -DHAVE_NDISASM -DHAVE_CONFIG_H -I../nasm -o objdump elftools.c disasm.c sync.c insnsd.o ../nasm/insnsb.c insnsn.c regs.c regdis.c ../nasm/nasmlib.c
```

Install copies of elftools under the names below or use `elftools nm ...`
and so on. The smaller binary includes objdump's table and hex views only.
Use trusted input files up to 64 MiB. Basic range and format checks catch
truncation and unsupported inputs. No extended ELF indexes, ELF32, thin
archives or dynamic linking are required by the supported profile.

- `nm -g foo.o`, `nm -Au libfoo.a`, `nm --defined-only foo.o` and
  `nm -nS foo.o` list symbols. The guest's TinyCC executables typically
  have no static symbols. Inspect the original objects or GNU archives.
- `size foo.o libfoo.a` reports allocated text, data and BSS sizes.
  `size -A foo.o` lists individual sections including metadata.
- `readelf -hlSsr file` reports the ELF header, segments, sections,
  symbols and relocations. Unknown relocation numbers remain visible
  in the low 32 bits of the info column.
- `objdump -fphtr file`, `objdump -s -j .data foo.o` and
  `objdump -d foo.o` inspect headers, tables, section bytes and code.
  Disassembly uses Intel syntax and NASM's 32-bit origin for relative
  addresses. Instructions outside NASM 2.10.09's repertoire can appear
  as literal bytes.
- `strip -o small app` or `objcopy -S app small` removes the section
  directory and bytes past the last segment from static executables.
  `strip app` replaces the original. Load offsets, permissions and TLS
  segments are retained. Use `readelf -l small` on the result.
- `objcopy -O binary app flat.bin` emits allocated, file-backed sections
  at load addresses with zero padding between sections. Overlapping
  sections are rejected. Select an individual section of a relocatable
  object with `objcopy -O binary -j .text foo.o code.bin` or
  `objcopy --dump-section .text=code.bin foo.o`. No relocations are applied.
  The input must differ from a raw binary destination. Output replacement
  uses a sibling temporary file and rename.

On Linux x86-64 with GNU binutils run
`python3 ports/srvros/elftools/test_host.py build/selfhost/sdk/nasm`
after preparing selfhost sources. Omit the NASM argument for the smaller
build. The tests compare GNU symbol, size and section results and check
truncated inputs, output preservation, a static executable and disassembly.
For guest validation, compile a small object and executable with the guest
compiler, inspect both as above and run the stripped copy on a disposable
image. Host checks alone do not establish execution in SrvrOS.
