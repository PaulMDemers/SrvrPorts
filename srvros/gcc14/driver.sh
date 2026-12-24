set -e
/fat/bin/cc -DSRVRPORTS -DSRVROS_GCC14 -o gcc ../port/driver.c
/fat/bin/cc -DSRVRPORTS -DSRVROS_GCC14 -o g++ ../port/driver.c
/fat/bin/cc -c -o support.o.tmp ../port/cxx.c
/fat/bin/mv support.o.tmp support.o
