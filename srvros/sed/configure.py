"""Configure the pinned GNU sed release against the matched SrvrOS SDK."""
import os
from pathlib import Path
from shlex import join
import subprocess
import sys


source, target, zig, sdk = (Path(arg).resolve() for arg in sys.argv[1:])
port = Path(__file__).resolve().parent
target.mkdir()
build_host = subprocess.check_output(
    [source / "build-aux/config.guess"], text=True).strip()
env = dict(
    os.environ,
    CC=join([sys.executable, str(port / "compiler.py"), str(zig), str(sdk)]),
    AR=join([str(zig), "ar"]),
    RANLIB=join([str(zig), "ranlib"]),
    CPPFLAGS=join(["-include", str(sdk / "include" / "limits.h"), "-I",
                   str(port.parent / "diffutils" / "compat")]),
    CFLAGS=join(["-O2", "-g", "-ffunction-sections", "-fdata-sections",
                 f"-ffile-prefix-map={port.parents[2]}=."]),
    LC_ALL="C",
    TZ="UTC",
    # The SDK provides allocation, delimiter retention and EOF semantics.
    # Guest fixtures exercise these through the live sed input path.
    gl_cv_func_working_getdelim="yes",
)
subprocess.run(
    [source / "configure", f"--build={build_host}", "--host=x86_64-unknown-none",
     "--disable-nls", "--without-selinux", "--with-included-regex"],
    cwd=target, env=env, check=True,
)

# The SDK supplies getdelim. The bounded runtime avoids FILE-introspection
# helpers that require private libc layouts, so omit those two fallback objects.
makefile = target / "Makefile"
contents = makefile.read_text()
object_list = "lib_libsed_a_OBJECTS = $(am_lib_libsed_a_OBJECTS)"
if contents.count(object_list) != 1:
    raise SystemExit("unexpected GNU sed Automake object list")
replacement = (
    "lib_libsed_a_OBJECTS = $(filter-out lib/libsed_a-fwriting.o "
    "lib/libsed_a-fseterr.o,$(am_lib_libsed_a_OBJECTS))"
)
makefile.write_text(contents.replace(object_list, replacement))
