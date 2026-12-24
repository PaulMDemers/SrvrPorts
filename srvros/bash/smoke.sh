# Run with the staged Bash, from its own build directory.
set -eu
if [[ $OSTYPE == srvros && -x /devkit/sdk/bin/cc ]]; then
    export PATH=/devkit/sdk/bin:/fat/bin:/
fi
[[ ${BASH_VERSINFO[0]} == 5 && ${BASH_VERSINFO[1]} == 3 ]]
[[ -c /dev/null ]]
printf 'discard\n' >/dev/null 2>&1
if read -r unexpected </dev/null; then exit 1; fi
options=(--enable-demo --prefix=/devkit/sdk)
for opt in "${options[@]}"; do
    case $opt in
        --enable-*) feature=${opt#--enable-} ;;
        --prefix=*) prefix=${opt#*=} ;;
    esac
done
[[ $feature == demo && $prefix == /devkit/sdk ]]
probe() {
    local number=$1
    printf '%s\n' "$((number * 7))" | cat | cat
}
answer=$(probe 6)
[[ $answer == 42 ]]
if command false; then exit 1; fi
work=bash-check-$$
mkdir "$work"
(
    cd "$work"
    exec 5>config.log
    printf 'checking %s\n' "$feature" >&5
    cat >conftest.c <<'END_C'
#include <stdio.h>
int main(void) { puts("configured"); return 0; }
END_C
    ac_link='cc -o conftest conftest.c >&5 2>&1'
    eval "$ac_link"
    [[ -x ./conftest && $(./conftest) == configured ]]
    exec 5>&-
    printf '%s\n' 'ac_cv_demo=yes' >config.cache
    printf '%s\n' 'test_value=7' >>config.cache
    . ./config.cache
    [[ $ac_cv_demo == yes && $test_value -eq 7 ]]
    IFS= read -r first <config.log
    [[ $first == 'checking demo' ]]
    rm conftest conftest.c config.log config.cache
)
rm -r "$work"
printf '%s\n' BASH_SMOKE_OK
