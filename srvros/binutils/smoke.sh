set -e
./gas --64 -g -o probe.o probe.s
./gld -r -o combined.o probe.o
./c++filt _Z11srvr_squarei
./addr2line -f -s -j .text -e combined.o 0
echo GNU_BINUTILS_OK
