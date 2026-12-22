import json
import os
import sys

assert sys.version_info[:2] == (3, 10)
numbers = [x * x for x in range(8)]
assert sum(numbers) == 140
with open("manifest.json", "w", encoding="utf-8") as out:
    json.dump({"name": "Sketch", "objects": numbers}, out)
with open("manifest.json", encoding="utf-8") as src:
    assert json.load(src)["objects"] == numbers
assert os.stat("manifest.json").st_size > 0
print("CPYTHON_SMOKE_OK")
