set -e
export PATH=/devkit/sdk/bin:/devkit/sdk/autoconf:/devkit/sdk/automake:/fat/bin:/
export CONFIG_SHELL=/devkit/sdk/bin/dash
export SHELL=/devkit/sdk/bin/dash
export MAKE=/fat/bin/gmake
./aclocal
./automake --add-missing --copy
/devkit/sdk/autoconf/autoconf
echo AUTOMAKE_GENERATED
/devkit/sdk/bin/dash ./configure
/fat/bin/gmake check-local
echo AUTOMAKE_OK
