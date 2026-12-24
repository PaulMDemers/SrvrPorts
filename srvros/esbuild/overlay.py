"""Adapt the pinned Go amd64 assembler and startup via go build -overlay."""
from pathlib import Path
import json
import os
import re
import sys

root = Path(os.environ['GOROOT']) / 'src'
out = Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True)
files = {}


def replace(name, text):
    dest = out / name.replace('/', '_')
    dest.write_text(text)
    files[str(root / name)] = str(dest)


# Request an external link for the SrvrOS CRT and SDK. No cgo callbacks or
# Linux C objects participate in the link.
for p in (root / 'runtime/cgo').iterdir():
    if p.suffix in ('.go', '.s', '.S', '.c'):
        files[str(p)] = ''
replace('runtime/cgo/cgo.go', 'package cgo\n')
name = 'runtime/asm_amd64.s'
s = (root / name).read_text()
# Process and worker TLS are already installed by the SrvrOS kernel.
start = s.index('\tLEAQ\truntime·m0+m_tls(SB), DI')
s = s[:start] + s[s.index('ok:\n', start):]
replace(name, s)
name = 'runtime/os_linux.go'
s = (root / name).read_text()
start = s.index('func sysargs(')
s = s[:s.index('{', start)+1] + '\n\tphysPageSize = 4096\n' + s[s.index('\n}', start):]
replace(name, s.replace('"internal/goarch"', "") + '\n//go:cgo_import_static srvcall\n')
name = 'runtime/signal_unix.go'
s = (root / name).read_text().replace('const preemptMSupported = true', 'const preemptMSupported = false')
s = s.replace('func initsig(preinit bool) {', 'func initsig(preinit bool) {\n\treturn')
replace(name, s)

# The syscall implementation moved into a linux subpackage in newer Go versions.
syscalls = 'internal/runtime/syscall/asm_linux_amd64.s'
if not (root / syscalls).exists():
    syscalls = 'internal/runtime/syscall/linux/asm_linux_amd64.s'
for name in ('runtime/sys_linux_amd64.s', 'runtime/time_linux_amd64.s',
             syscalls, 'syscall/asm_linux_amd64.s'):
    s = (root / name).read_text()
    if name.startswith('runtime/sys_'):
        # Pass the Go m, g, mstart and child entry explicitly instead of
        # relying on Linux clone to duplicate the parent's registers.
        start = s.index('\tMOVQ\t$0, DX', s.index('TEXT runtime·clone('))
        end = s.index('\t// In parent', start)
        s = s[:start] + '''	MOVQ	mp+16(FP), DX
	MOVQ	gp+24(FP), R10
	MOVQ	fn+32(FP), R8
	LEAQ	runtime·srvChild(SB), R9
	MOVL	$SYS_clone, AX
	SYSCALL
''' + s[end:]
        s = s.replace("\tJEQ\t3(PC)\n\tMOVL\tAX, ret+40(FP)", "\tMOVL\tAX, ret+40(FP)")
        start = s.index('\t// In child, on new stack.')
        end = s.index('\t// If g or m', start)
        s = s[:start] + '''TEXT runtime·srvChild(SB),NOSPLIT|NOFRAME,$0
	MOVQ	0(DI), R13
	MOVQ	8(DI), R9
	MOVQ	16(DI), R12
	MOVQ	24(DI), SP
''' + s[end:]
    s = re.sub(r'^\s*SYSCALL\s*$', '\\n\\tMOVQ\\t$srvcall(SB), R11\\n\\tCALL\\tR11\\n', s, flags=re.M)
    replace(name, s)
name = 'syscall/exec_unix.go'
s = (root / name).read_text()
s = s.replace('errorspkg "errors"', '')
start = s.index('func forkExec(')
end = s.index('\n}', start) + 2
replace(name, s[:start] + Path(__file__).with_name('spawn.go.in').read_text() + s[end:])

(out / 'overlay.json').write_text(json.dumps({'Replace': files}, indent=2))
