set -e
/devkit/sdk/bin/g++ -nostdinc++ -nostdlib++ -Iinclude -o smoke smoke.cpp libuclibcxx.a
./smoke
