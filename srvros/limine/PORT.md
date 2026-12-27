# Limine BIOS and UEFI CD builds on SrvrOS

The self-hosting live CD builds both loaders from Limine 11.4.1 sources.
This profile targets a trusted, single-CPU x86-64 Q35 VM with a serial
console, ISO 9660 CD and either UEFI with GOP or BIOS with VBE. The normal host-built release and the earlier bootstrap
CD still have their own boot dependencies.

The matched SrvrOS GCC 14.4 UEFI profile uses the same source selection
and NASM objects. The PE writer accepts `--selector` to link the developer
entry from `selector.o` instead of `boot.o`, writing `selector.efi` alongside
the ordinary `BOOTX64.EFI`. Only the developer disk layout uses this variant.

## Inputs

`prepare.py` checks SHA-256 before extracting or adapting these upstream
files. The hashes establish repeatability. No release signatures were checked.

| Input | SHA-256 |
| --- | --- |
| [Limine v11.4.1](https://codeload.github.com/limine-bootloader/limine/tar.gz/refs/tags/v11.4.1), commit `1276c44024e708f25a5aa13e3c7dc58a5c205a64` | `25ce7ed70ad9878e5e68d47f76a314e87ec03498b45d083f24e303a4e7002f16` |
| [Protocol header at Limine's bootstrap pin](https://raw.githubusercontent.com/limine-bootloader/limine-protocol/8d9a92abd953882aa9b08cdc002544b79d065925/include/limine.h) | `bf0f2aff9395fe158c7268498dff8841d700c5544ee987a2b80294adae4deeec` |
| [PicoEFI at Limine's bootstrap pin](https://codeload.github.com/PicoEFI/PicoEFI/tar.gz/f8a9b101530051eee98c4a6457ccbd91dfb5caa9), headers only | `7451be30884811599d8d2b7106c58455c1bc7c0d9c32f52bd36850299f43a35c` |
| [NASM 2.10.09](https://www.nasm.us/pub/nasm/releasebuilds/2.10.09/nasm-2.10.09.tar.xz) | `9ffd9f910c783ee798cf2986cec01ebeeb01ba0ecacef64d2d4bea927c41fbf2` |

See [Limine COPYING](../../upstream/limine/COPYING), the 0BSD protocol
header, limlz notices in `limlzpack.c` and `decompressor.asm`, [PicoEFI COPYING](../../upstream/picoefi/COPYING)
and [NASM LICENSE](../../upstream/nasm/LICENSE). Retain individual source
notices. The compiler, freestanding headers and i386 runtime come from
the [matched TinyCC 0.9.27 port](../tinycc/PORT.md).

## Build and limits

The one-time source staging step uses Python and patch in SrvrOS's host
checkout. It selects C, headers, NASM sources and NASM's release-generated
C tables. The installed CD carries the adapted sources, build scripts and
object list. No configure, Perl, GNU linker, object file or bootloader
binary is needed as input to the onboard loader build.

The guest runs these steps as part of `/build/sdk/rebuild.sh`.

1. The freshly rebuilt x86-64 compiler builds a second TinyCC targeting
   freestanding i386, a static linker, Limine's limlz compressor and NASM.
   NASM enables bin, ELF32 and ELF64 output and allows the long-mode handoff in a
   BITS 64 region of an ELF32 object.
2. `bios.patch` adapts checked arithmetic, unsupported builtins and assembly
   spelling. Range overflows which would skip a loop iteration now halt the
   boot. Optional device tree and Flanterm requests are omitted. `bios/boot.c`
   selects the first entry via Limine's disk config parser and dispatches
   directly to its Limine protocol loader. There is no interactive editor
   or recovery menu. URI hash mismatches stop the boot.
3. `ld32.c` lays out .entry and .realmode below 64 KiB, then stage 2,
   stage 3 and zero-initialized storage according to the BIOS linker script.
   It supports only matched little-endian ELF32 inputs and R_386_16,
   R_386_32 and R_386_PC32 relocations. It pairs the stages using the first
   20 bytes of a SHA-256 digest of the linked file with blank ID slots.
   This is a consistency check. Use only trusted inputs.
4. limlzpack compresses stage 2 with its CRC. NASM assembles the upstream
   decompressor and CD sector with the newly compressed payload. The
   guest ISO writer fills in the El Torito boot information table.

5. `uefi.patch` adapts the same sources for the UEFI entry, disk and
   memory services, graphics output, timekeeping and exit from boot
   services. `uefi/abi.asm` converts the firmware entry to the SysV ABI
   and bridges calls back to the Microsoft x64 ABI. This covers up to
   ten integer or pointer arguments. It supports the calls used here,
   without floating-point arguments, callbacks or aggregate returns.
   The profile requires that firmware load the resident image below
   4 GiB for Limine's 32-bit transition. Boot Loader Interface variables
   and interactive fallback are omitted.
6. The native x86-64 compiler and NASM build ELF64 objects.
   `pe64.c` shares the kernel linker's ELF64 reader, symbol resolution
   and relocation logic. It emits an unsigned PE32+ EFI application
   with separate code and data sections and DIR64 relocation blocks.
   The linker and ABI adapter take the place of PicoEFI startup objects.
   Only the pinned PicoEFI headers enter compilation.
7. SrvrOS's ISO writer builds the 4 MiB FAT16 image in memory. Its only
   file is `/EFI/BOOT/BOOTX64.EFI` from the guest link. A final El Torito
   section with platform ID `0xef` points at that image. Both loaders
   use the same kernel, initramfs and Limine configuration on the CD.

## Checks

From the matched OS root run `tools/host-env.sh make selfhost-sources`
to verify the pins and prepare the source-only workspace. The full test
`tools/host-env.sh make smoke-selfhost-uefi SELFHOST_KVM=1` uses the previous
native-system CD once as a seed. It checks the guest-built boot files,
boots the resulting CD under OVMF, compares a freshly built successor byte for byte
and runs the offline diskless test. Omit the KVM option for emulation.
Use `smoke-selfhost` for the BIOS path. The test reads the guest EFI
file from the FAT image with mtools when available.

At the resulting SrvrOS monitor run
`run /fat/bin/sh /build/sdk/rebuild.sh`. Expect `SELFHOST_LIMINE`, `SELFHOST_UEFI` and
`SELFHOST_COMPLETE`. The ISO is `/build/sdk/system/srvros.iso`.
The source kit is specific to this CD. Secure Boot, USB or HDD installation,
other boot protocols, multi-CPU machines and physical hardware are outside
the test scope.
