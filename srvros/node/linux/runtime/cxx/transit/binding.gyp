{
  "targets": [{
    "target_name": "transit",
    "sources": ["transit.cc", "percentile.c"],
    "include_dirs": ["<!@(node -p \"require('node-addon-api').include\")"],
    "cflags_cc": ["-std=c++17", "-fno-exceptions", "-fno-rtti"],
    "defines": ["NAPI_DISABLE_CPP_EXCEPTIONS"]
  }]
}
