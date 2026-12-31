# Build-only compiler, using the package objects from the same native session.
set -e
export PATH=/build/portkit-bin:/fat/bin:/
cd /out/sdk
mkdir bridge
cd bridge
cc -o native ../port/native.c
# The GCC 4.2 package normally uses a small sbrk arena. Large generated
# instruction tables need the same private mmap arena as the newer compiler.
echo '#include "compat.h"' > alloc.c
cat ../port/heap.c >> alloc.c
cc -I../port -I/out/ports/srvros/tinycc/bootstrap -Dboot_cas=port_heap_cas -Dboot_exchange=port_heap_exchange -r -o heap.o alloc.c /out/os/tools/portkit/heap-lock.S
cp ../prerequisites/gcc/gen-stdio.o stdio.o
cp /out/local/lib/gcc/app.ld app.ld
cd ../prerequisites/gcc/build
cc -o /out/sdk/bridge/old-c c.o backend.o libcpp.o libdecnumber.o libiberty.o /out/sdk/bridge/heap.o ../gen-stdio.o
cc -o /out/sdk/bridge/old-cxx cp.o backend.o libcpp.o libdecnumber.o libiberty.o /out/sdk/bridge/heap.o ../gen-stdio.o
cd /out/sdk/bridge
echo GCC42_BOOTSTRAP_READY
