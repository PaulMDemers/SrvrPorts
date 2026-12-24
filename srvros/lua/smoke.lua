assert(_VERSION == "Lua 5.4")
assert(package.path:find("/out/local/share/lua/5.4/?.lua", 1, true))
assert(package.cpath == "")
package.path = "./?.lua"
local times_seven = require("live_module")
assert(times_seven(6) == 42)
assert(not pcall(times_seven, {}))
local values = {3, 2, 1}
table.sort(values)
assert(table.concat(values, ",") == "1,2,3")
assert(math.sqrt(81) == 9)
print("LUA_SCRIPT_OK")
