set -e
./gcc -O2 -o ctest probe.c
./ctest
./g++ -O2 -o cpptest probe.cpp
./cpptest
./g++ -O2 -o vector-test container.cpp
./vector-test
