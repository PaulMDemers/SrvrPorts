set -e
../sdk/bin/python3 -B -S ../port/stdcxx.py support
./native hosted.args ../port/hosted.c hosted.o
./native hosted.args ../port/posix_stdio.c posix-stdio.o
./native hosted.args ../port/posix_wchar.c posix-wchar.o
./native hosted.args ../port/driver.c driver.o
../sdk/bin/gld -static --gc-sections -z max-page-size=4096 -T app.ld -o gcc2 ../sdk/lib/crt0.o driver.o ../sdk/lib/libsrvros.a libgcc.a
chmod +x gcc2
