#include <stdio.h>
#include <lua.h>
#include <lauxlib.h>
#include <lualib.h>

int main(void)
{
    lua_State *L = luaL_newstate();
    if (!L) return 1;
    luaL_openlibs(L);
    int status = luaL_dostring(L, "return math.abs(-6) * 7");
    int ok = status == LUA_OK && lua_isinteger(L, -1) && lua_tointeger(L, -1) == 42;
    if (status != LUA_OK) fprintf(stderr, "embed: %s\n", lua_tostring(L, -1));
    lua_close(L);
    if (!ok) return 1;
    puts("LUA_EMBED_OK");
    return 0;
}
