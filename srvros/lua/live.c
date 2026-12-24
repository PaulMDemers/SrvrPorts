/* Build upstream's single translation unit as an embeddable static library. */
#define MAKE_LIB
#define LUA_USE_POSIX
#define LUA_TMPNAMTEMPLATE "/build/lua_XXXXXX"
#define LUA_PATH_DEFAULT \
    "/out/local/share/lua/5.4/?.lua;/out/local/share/lua/5.4/?/init.lua;" \
    "/fat/?.lua;/fat/?/init.lua;/fat/lib/lua/5.4/?.lua;/fat/lib/lua/5.4/?/init.lua;" \
    "./?.lua;./?/init.lua"
#define LUA_CPATH_DEFAULT ""
#define NDEBUG
#include "onelua.c"
