set -e
/fat/bin/cc -o native ../port/native.c
../sdk/bin/python3 -B -S ../port/stdcxx.py
sh std.sh
