{
  "targets": [
    {
      "target_name": "payload",
      "sources": ["payload.cc"],
      "cflags_cc": ["-std=c++17"],
      "include_dirs": ["zlib"],
      "dependencies": ["deflate"]
    },
    {
      "target_name": "deflate",
      "type": "static_library",
      "sources": [
        "zlib/adler32.c", "zlib/compress.c", "zlib/crc32.c",
        "zlib/deflate.c", "zlib/inffast.c", "zlib/inflate.c",
        "zlib/inftrees.c", "zlib/trees.c", "zlib/uncompr.c",
        "zlib/zutil.c"
      ],
      "cflags_c": ["-std=c99"],
      "defines": ["__STDC_NO_ATOMICS__=1"]
    }
  ]
}
