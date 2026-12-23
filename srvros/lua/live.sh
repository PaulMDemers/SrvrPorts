set -e
cp "$1/live.c" live.c
cc -I. -c -o live.o live.c
ar rcs liblua.a live.o
cc -I. -DLUA_USE_POSIX -o lua lua.c -L. -llua
echo 'return function(x) return x * 7 end' > live_module.lua
./lua -E -v "$1/smoke.lua"
cc -I. -o embed "$1/embed.c" -L. -llua
./embed
echo LUA_LIVE_OK
