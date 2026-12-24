set -e
./gcc -O2 -DEXTERNAL -o ctest probe.c multiply.c
./ctest
./g++ -O2 -o cpptest probe.cpp
./cpptest
./g++ -O2 -o vector-test container.cpp
./vector-test
