set -e
cd /out/sdk/bridge
export PATH=/out/sdk/sdk/bin:/fat/bin:/
export PYTHONHOME=/out/sdk/sdk
chmod +x ../sdk/bin/python3
chmod +x ../sdk/bin/awk
chmod +x ../sdk/bin/gas
chmod +x ../sdk/bin/gld
../sdk/bin/python3 -B -S /out/ports/srvros/gcc49/bridge.py
sh libs.sh
sh options.sh
sh tables.sh
sh backend.sh
sh front.sh
sh cc1.sh
sh cc1plus.sh
../sdk/bin/python3 -B -S /out/ports/srvros/gcc49/headers.py
echo GCC49_BOOTSTRAP_READY
