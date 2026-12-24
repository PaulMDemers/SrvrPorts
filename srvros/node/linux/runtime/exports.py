"""Generate the import table from the public, preprocessed Node-API header."""
import re
import sys

names = set(re.findall(r'API_IMPORT[^;]*?\b((?:napi|node_api)_\w+)\s*\(', sys.stdin.read()))
# Registration goes through napi_register_module_v1, never a constructor.
names.discard("napi_module_register")
if not {"napi_create_function", "napi_get_cb_info"} <= names:
    raise SystemExit("missing Node-API declarations")
for name in sorted(names):
    print(f"EXPORT({name})")
