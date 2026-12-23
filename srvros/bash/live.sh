set -e
sh "$1/live-generators.sh" "$1"
cc=cc
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b0.o shell.c eval.c y.tab.c general.c make_cmd.c print_cmd.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b6.o dispose_cmd.c execute_cmd.c variables.c copy_cmd.c error.c expr.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b12.o flags.c nojobs.c subst.c hashcmd.c hashlib.c mailcheck.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b18.o trap.c input.c unwind_prot.c pathexp.c sig.c test.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b24.o version.c alias.c array.c arrayfunc.c assoc.c braces.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b30.o bracecomp.c bashhist.c bashline.c siglist.c list.c stringlib.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b36.o locale.c findcmd.c redir.c pcomplete.c pcomplib.c syntax.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b42.o xmalloc.c support/signames.c builtins/alias.c builtins/bind.c builtins/break.c builtins/builtin.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b48.o builtins/caller.c builtins/cd.c builtins/colon.c builtins/command.c builtins/declare.c builtins/echo.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b54.o builtins/enable.c builtins/eval.c builtins/getopts.c builtins/exec.c builtins/exit.c builtins/fc.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b60.o builtins/fg_bg.c builtins/hash.c builtins/help.c builtins/history.c builtins/jobs.c builtins/kill.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b66.o builtins/let.c builtins/read.c builtins/return.c builtins/set.c builtins/setattr.c builtins/shift.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b72.o builtins/source.c builtins/suspend.c builtins/test.c builtins/times.c builtins/trap.c builtins/type.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b78.o builtins/ulimit.c builtins/umask.c builtins/wait.c builtins/pushd.c builtins/shopt.c builtins/printf.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b84.o builtins/mapfile.c builtins/builtins.c builtins/common.c builtins/evalstring.c builtins/evalfile.c builtins/getopt.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b90.o builtins/bashgetopt.c lib/sh/clktck.c lib/sh/clock.c lib/sh/oslib.c lib/sh/itos.c lib/sh/zread.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b96.o lib/sh/zwrite.c lib/sh/shtty.c lib/sh/shmatch.c lib/sh/eaccess.c lib/sh/netconn.c lib/sh/mbschr.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b102.o lib/sh/reallocarray.c lib/sh/timeval.c lib/sh/makepath.c lib/sh/pathcanon.c lib/sh/pathphys.c lib/sh/tmpfile.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b108.o lib/sh/stringlist.c lib/sh/stringvec.c lib/sh/spell.c lib/sh/shquote.c lib/sh/strtrans.c lib/sh/mailstat.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b114.o lib/sh/fmtulong.c lib/sh/fmtullong.c lib/sh/fmtumax.c lib/sh/zcatfd.c lib/sh/zmapfd.c lib/sh/winsize.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b120.o lib/sh/zgetline.c lib/sh/mbscmp.c lib/sh/mbsncmp.c lib/sh/uconvert.c lib/sh/ufuncs.c lib/sh/casemod.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b126.o lib/sh/input_avail.c lib/sh/mbscasecmp.c lib/sh/fnxform.c lib/sh/unicode.c lib/sh/shmbchar.c lib/sh/strvis.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b132.o lib/sh/strscpy.c lib/sh/anonfile.c lib/sh/compat.c lib/sh/utf8.c lib/sh/random.c lib/sh/timers.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b138.o lib/sh/wcsnwidth.c lib/glob/glob.c lib/glob/strmatch.c lib/glob/smatch.c lib/glob/xmbsrtowcs.c lib/glob/gmisc.c
$cc -DSHELL -DHAVE_CONFIG_H -I. -Iinclude -Ilib -Ibuiltins -r -o b144.o lib/tilde/tilde.c srvros.c
$cc -r -o part0.o b0.o b6.o b12.o b18.o b24.o b30.o b36.o b42.o b48.o b54.o b60.o b66.o
$cc -r -o part12.o b72.o b78.o b84.o b90.o b96.o b102.o b108.o b114.o b120.o b126.o b132.o b138.o
$cc -r -o part24.o b144.o
$cc -o bash alloca.S part0.o part12.o part24.o
./bash "$1/smoke.sh"
