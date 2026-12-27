"""Stage GNU as and ld for the native GCC 14 SDK."""
from pathlib import Path
import hashlib
import subprocess
import tarfile
import tempfile
import shutil
import sys

HERE = Path(__file__).resolve().parent
SKIP = set("""HAVE_BYTESWAP_H HAVE_DECL_BSWAP_16 HAVE_DECL_BSWAP_32 HAVE_DECL_BSWAP_64 HAVE_X86_SHA1_HW_SUPPORT ENABLE_LIBCTF SUPPORT_ERROR_HANDLING_SCRIPT USE_MMAP HAVE_MMAP HAVE_MPROTECT
HAVE_GLOB HAVE_MADVISE HAVE_GETRLIMIT HAVE_GETRUSAGE HAVE_DLFCN_H HAVE_SYS_FILE_H
HAVE_MEMORY_H HAVE_GETPAGESIZE HAVE_STRSIGNAL HAVE_ST_MTIM_TV_NSEC HAVE_ST_MTIM_TV_SEC
HAVE_ALLOCA_H HAVE_DECL_FOPEN64 HAVE_DECL_FSEEKO64 HAVE_DECL_FTELLO64 HAVE_FOPEN64
HAVE_FSEEKO64 HAVE_FTELLO64 HAVE_CANONICALIZE_FILE_NAME HAVE_LIBGEN_H HAVE_SYS_PARAM_H
HAVE_SYS_RESOURCE_H HAVE_SYS_WAIT_H HAVE_TIMES HAVE_SYS_TIMES_H HAVE_SYS_MMAN_H""".split())


def stage(src, ref, dest):
    dest.mkdir(parents=True)
    commands = []
    for line in (HERE/'units').read_text().splitlines():
        project, *files = line.split()
        target = dest/project
        target.mkdir(exist_ok=True)
        config = (ref/project/'config.h').read_text()
        config = ''.join(line for line in config.splitlines(True)
                         if not (line.startswith('#define ') and line.split()[1] in SKIP))
        config = config.replace('#define TLS thread_local', '#define TLS')
        config += (HERE/'profile.h').read_text()
        if project == 'ld':
            config += '#define DEFAULT_EMULATION "elf_x86_64"\n'
        (target/'config.h').write_text(config)
        for file in files:
            unit = project+'/'+file+'.c'
            obj = unit[:-2]+'.o'
            path = src/unit if (src/unit).exists() else ref/unit
            text = path.read_bytes()
            if unit == "gas/messages.c":
                text = text.replace(b"strsignal (signo)", b"\"signal\"")
            if unit == "libiberty/xvasprintf.c":
                text = text[:text.index(b"  int total_width =")] + b"""  va_list probe;
  va_copy (probe, args);
  int size = vsnprintf (NULL, 0, format, probe);
  va_end (probe);
  if (size < 0) xexit (1);
  result = (char *) xmalloc ((size_t)size + 1);
  if (vsnprintf (result, (size_t)size + 1, format, args) != size) xexit (1);
  return result;
}
"""
            if unit == "ld/ldmain.c":
                text = text.replace(b"ctime (start)",b"\"(unavailable)\\n\"")
            if unit == 'bfd/cache.c':
                needle = b'abfd->iovec = &cache_iovec;'
                if text.count(needle) != 1:
                    raise ValueError("unexpected BFD cache initializer")
                text = text.replace(needle,b'if (abfd->direction == write_direction)\n    setvbuf ((FILE *) abfd->iostream, NULL, _IONBF, 0);\n  '+needle)
            (dest/unit).parent.mkdir(exist_ok=True)
            (dest/unit).write_bytes(text)
            commands.append(f'-DHAVE_CONFIG_H -I{project} -Igas/config -Ibfd -Iinclude -I. -c -o {obj} {unit}')
    for project in ('bfd','gas','ld','libsframe','libiberty','include','opcodes'):
        for root in (src,ref):
            for path in (root/project).rglob("*"):
                if path.suffix not in (".h", ".def"):
                    continue
                if path.name=='config.h' or 'testsuite' in path.parts:
                    continue
                out = dest/path.relative_to(root)
                out.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(path,out)
    shutil.copyfile(src/"libctf/swap.h",dest/"libsframe/swap.h")
    for name in ["ld/ldlex.c", "gas/config/tc-i386-ginsn.c", "gas/config/tc-i386-intel.c"]:
        shutil.copyfile(src/name,dest/name)
    (dest/'ld/ldemul-list.h').write_text('extern ld_emulation_xfer_type ld_elf_x86_64_emulation;\n#define EMULATION_LIST &ld_elf_x86_64_emulation, 0\n')
    (dest/'units').write_text('\n'.join(commands)+'\n')


    steps = ['set -e', 'cd /out/sdk/newbfd', 'mkdir -p bin', 'cc=/out/sdk/stage2/gcc',
             '$cc --version', '$cc -c -o heap.o heap.c']
    for line in commands:
        unit = line.split()[-1]
        steps.extend(['echo BFDCC ' + unit, '$cc ' + line])
    for tool, project in [('gas', 'gas'), ('gld', 'ld')]:
        objs = [line.split()[-2] for line in commands
                if line.split()[-1].split('/')[0] in (project, 'libiberty', 'libsframe', 'bfd')]
        args = ['-static', '--gc-sections', '-z', 'max-page-size=4096', '-T', '../work/hosted.ld',
                '-o', 'bin/'+tool, '../sdk/lib/crt0.o', 'heap.o', *objs, '--start-group',
                '../sdk/lib/libz.a', '../sdk/lib/libsrvros.a', '../work/libgcc.a', '--end-group']
        (dest/(tool+'.rsp')).write_text('\n'.join(args)+'\n')
        steps.extend(['../sdk/bin/gld @'+tool+'.rsp', 'chmod +x bin/'+tool, 'bin/'+tool+' --version'])
    steps.append('echo BINUTILS245_READY')
    (dest/'build.sh').write_text('\n'.join(steps)+'\n')
    for file in ('COPYING', 'COPYING3', 'COPYING.LIB', 'COPYING3.LIB'):
        shutil.copyfile(src/file, dest/file)


DIGEST = "5fe101e6fe9d18fdec95962d81ed670fdee5f37e3f48f0bef87bddf862513aa5"


def prepare(archive, dest):
    """Use the release generators for target headers and the ELF emulation.
    No configured executable or object is included in the guest build."""
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("expected GNU binutils-2.45.1.tar.xz")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode="r:xz") as tar:
                tar.extractall(tmp, filter="data")
            src = tmp / "binutils-2.45.1"
            ref = tmp / "config"
            ref.mkdir()
            subprocess.run([src / "configure", "--disable-nls", "--disable-gdb",
                            "--disable-sim", "--disable-gprof", "--disable-gprofng",
                            "--disable-gold", "--disable-werror", "--disable-plugins",
                            "--disable-shared", "--without-zstd", "--without-system-zlib",
                            "--disable-compressed-debug-sections", "--disable-multilib",
                            "--target=x86_64-elf", "CFLAGS=-O0"], cwd=ref, check=True)
            subprocess.run(["make", "-j2", "MAKEINFO=true", "configure-ld", "configure-gas",
                            "configure-libsframe"], cwd=ref, check=True)
            subprocess.run(["make", "MAKEINFO=true", "eelf_x86_64.c"], cwd=ref/"ld", check=True)
            stage(src, ref, dest)


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
