set -e
export PATH=/devkit/sdk/bin:/devkit/sdk/autoconf:/devkit/sdk/automake:/fat/bin:/
export CONFIG_SHELL=/devkit/sdk/bin/dash
export SHELL=/devkit/sdk/bin/dash
export MAKE=/fat/bin/gmake
/devkit/sdk/bin/dash -c 'echo discard >/dev/null && cat </dev/null && echo REDIRECT_OK'
./autoconf -o configure configure.ac
echo AUTOCONF_GENERATED
/devkit/sdk/bin/dash ./configure
echo AUTOCONF_OK
