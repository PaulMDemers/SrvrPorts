# Run in a fresh workspace on the supplied development disk.
set -e
cd /out/sdk
mkdir work
cd work
export PATH=/out/sdk/sdk/bin:/fat/bin:/
export PYTHONHOME=/out/sdk/sdk
chmod +x ../sdk/bin/awk
chmod +x ../sdk/bin/gld
chmod +x ../sdk/bin/gas
chmod +x ../sdk/bin/python3
case "x$1" in
    x--bridge) ../sdk/bin/python3 -B -S ../port/configure.py --bridge ;;
    x) chmod +x ../sdk/bin/clang++
       ../sdk/bin/python3 -B -S ../port/configure.py ;;
    *) exit 2 ;;
esac
sh libs.sh
sh options.sh
sh helpers.sh
sh tables.sh
sh backend.sh
sh front.sh
sh ../port/linker.sh
sh cc1.sh
sh cody.sh
sh cc1plus.sh
sh ../port/driver.sh
sh ../port/check.sh
