set -e
./samu -t targets
./samu -j 1
./hello
./samu -j 1
echo SAMU_BUILD_OK
