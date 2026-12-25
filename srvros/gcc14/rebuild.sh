# Stay in this guest, using stage one as the only C/C++ compiler.
set -e
cd /out/sdk/work
export PATH=/out/sdk/sdk/bin:/fat/bin:/
export PYTHONHOME=/out/sdk/sdk
sh ../port/std.sh
sh ../port/hosted.sh
cd /out/sdk
mkdir stage2
cd stage2
../sdk/bin/python3 -B -S ../port/configure.py --rebuild
sh libs.sh
sh options.sh
sh helpers.sh
sh tables.sh
sh backend.sh
sh front.sh
sh cc1.sh
sh cody.sh
sh cc1plus.sh
cp ../work/gcc2 gcc
cp ../work/gcc2 g++
chmod +x gcc
chmod +x g++
sh ../port/verify.sh
