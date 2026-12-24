import gzip
import json
import os
import sys
import zipfile
import zlib

assert sys.version_info[:2] == (3, 10)
numbers = [x * x for x in range(8)]
assert sum(numbers) == 140
with open("manifest.json", "w", encoding="utf-8") as out:
    json.dump({"name": "Sketch", "objects": numbers}, out)
with open("manifest.json", encoding="utf-8") as src:
    assert json.load(src)["objects"] == numbers
assert os.stat("manifest.json").st_size > 0
assert "zlib" in sys.builtin_module_names
assert zlib.ZLIB_VERSION == zlib.ZLIB_RUNTIME_VERSION == "1.3.2"
payload = bytes(range(256)) * 256
compressed = zlib.compress(payload)
assert len(compressed) < len(payload)
assert zlib.decompress(compressed) == payload
partial = zlib.decompressobj()
start = partial.decompress(compressed, 100)
assert start + partial.copy().decompress(partial.unconsumed_tail) == payload
try:
    zlib.decompress(compressed[:-1])
except zlib.error:
    pass
else:
    raise AssertionError("accepted truncated zlib stream")

with gzip.open("payload.gz", "wb") as out:
    out.write(payload)
with gzip.open("payload.gz", "rb") as src:
    assert src.read() == payload
assert os.stat("payload.gz").st_size < len(payload)

with zipfile.ZipFile("package.zip", "w") as out:
    out.writestr(zipfile.ZipInfo("pkg/data.bin"), payload, zipfile.ZIP_DEFLATED)
    out.writestr(zipfile.ZipInfo("pkg/__init__.py"), b"answer = 42\n", zipfile.ZIP_DEFLATED)
with zipfile.ZipFile("package.zip") as src:
    entry = src.getinfo("pkg/data.bin")
    assert entry.compress_type == zipfile.ZIP_DEFLATED
    assert entry.compress_size < entry.file_size
    assert src.read(entry) == payload
    assert src.testzip() is None
sys.path.insert(0, "package.zip")
import pkg
assert pkg.answer == 42
print("CPYTHON_ZLIB_OK")
print("CPYTHON_SMOKE_OK")
