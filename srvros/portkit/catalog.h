/* Compiled into srvrports. Paths below are relative to the trusted checkout. */
static const struct source zlib_files[] = {
    {"LICENSE", "e32ff4e00d9d94930537635291da39e7e612703334bf6fde8c7f1686fe8a45a2"},
    {"adler32.c", "9cd1443a24ff2a3053961695bd432035c58347386a420d3388232376ebabe211"},
    {"compress.c", "41f1c7ad886012571cd481a2b1b6a83812e5125e90d995e298fde34d6c015614"},
    {"crc32.c", "da37f3483e77c20f64c28cf55d62d7bed9d62af33eb401be906835d84539b9c9"},
    {"crc32.h", "9a2223575183ac2ee8a247f20bf3ac066e8bd0140369556bdbdffc777435749e"},
    {"deflate.c", "ea9ca4eb51b1a71aaf214b99f4a9fab177253d6268cae8e4c26d44d1812e52c2"},
    {"deflate.h", "21f4ea0973dab272fb26e93305ccf8628c8dc07e6c5df09a9861825b1920ba5d"},
    {"gzclose.c", "35ea6e991a63095f797d8c4cc25817fac7a7155c2ba7dcdbbf648f7871c7ea40"},
    {"gzguts.h", "db7690315cda93c0742701365d5218932ff0e2e6b8713c95019553502ada7d2b"},
    {"gzlib.c", "c899344d02b22fd0bcb78392cdd2d175a801b3ceb5d3fbfde5ec420591537269"},
    {"gzread.c", "ee2b1141f7b78065147e787c8b4adb983c09c409aa5fe5782479e2664676d17c"},
    {"gzwrite.c", "2ce783294c688330c716bfe106f43167d3dae5be84994176bc304d205d4f5b04"},
    {"infback.c", "bf9788af31e08a4242fc9d36bc0ce1a7a667bbfd9edc51ff26146195ee2e528a"},
    {"inffast.c", "f96787a11bb7131ffd2221fb40db27f6a5a1dfb12f59c0bc388807010749c34a"},
    {"inffast.h", "05cc5dc9ff1da7b8b52a4bd8bda0d8a5c236a2f39efe84b941516ea13857e6c5"},
    {"inffixed.h", "fd7c4b1dbdacb283421d0675744aaecda44e840e183b5131448bac94564f6adb"},
    {"inflate.c", "90221ea7d762e7044057f6ad5013e969086c6ba3d3051716b7aa786d7a6362ec"},
    {"inflate.h", "e6a43bd0e24ab2cf5fa1dca630859e9a2f6a721f033f75faf179f5c0299e4fe2"},
    {"inftrees.c", "f7ee9ce5925fc9d1579c76e574feed85f5ca4ccddc446a7795578854bbc65743"},
    {"inftrees.h", "d3a7ea301d8ec514823d052a2e42af4636bc81a0cf07052f526030f208068fb8"},
    {"test/example.c", "be1b050aad808cdb016c01f42568d3a62ee37dd7b2b56bef0ade21be8d9fee0d"},
    {"trees.c", "a16217d5ea6d8342ff08afe5207b1dab620f05610e121dda55b4f9aae9de4f68"},
    {"trees.h", "bb0a9d3ca88ee00c81adb7c636e73b97085f6ef1b52d6d58edbe2b6dc3adeb4d"},
    {"uncompr.c", "953f5381650838d507b01499790bd64524433ea6ea29ea9325bf542af10cfe7d"},
    {"zconf.h", "cb7c2c84211473b4699223edd363d3207b43b9578e739b5bf638f42204ea6e0f"},
    {"zlib.h", "818667d6ab6a37fe7469cb06a7f0cb2c2cb2f2c948a03e5accf1a4a74bf3020a"},
    {"zutil.c", "1279908a15580224a2c1f377555ffdd150327fed71801aa77fc35978dcb741c8"},
    {"zutil.h", "a12243cc6d338ffad0c8e3500fbc05bc7fdcdc25a469393b1c2f7e5df307fff3"},
    {NULL, NULL}
};

static const struct source minigzip_files[] = {
    {"LICENSE", "e32ff4e00d9d94930537635291da39e7e612703334bf6fde8c7f1686fe8a45a2"},
    {"test/minigzip.c", "203b1a4623a11021f4b64c5f6b6a4addc1bcefac694cd48cac71ccce35d82c1d"},
    {NULL, NULL}
};

static const struct package catalog[] = {
    {"m4", "1.4.6", NULL, "m4", "m4-1.4.6.tar.gz",
     "130402a5751721771a3f3d5a71189ae744df9deb3f9988e15087c8b16a135310", NULL,
     {{"src/m4", "bin/m4"}, {"COPYING", "licenses/m4"}}},
    {"flex", "2.6.4", "m4", "flex", "flex-2.6.4.tar.gz",
     "e87aae032bf07c26f85ac0ed3250998c37621d95f8bd748b31f15b33c45ee995", NULL,
     {{"src/flex", "bin/flex"}, {"COPYING", "licenses/flex"}}},
    {"samurai", "1.3", NULL, "samurai", "samurai-1.3.tar.gz",
     "1bc020a9e133432df51911ac71cc34322f828934d9a2282ba2916d88c15976af", NULL,
     {{"samu", "bin/samu"}, {"LICENSE", "licenses/samurai"}}},
    {"pkgconf", "2.5.1", NULL, "pkgconf", "pkgconf-2.5.1.tar.xz",
     "cd05c9589b9f86ecf044c10a2269822bc9eb001eced2582cfffd658b0a50c243", NULL,
     {{"pkgconf", "bin/pkgconf"}, {"pkg-config", "bin/pkg-config"},
      {"COPYING", "licenses/pkgconf"}}},
    {"zlib", "1.3.2", NULL, "zlib", NULL, NULL, zlib_files,
     {{"libz.a", "lib/libz.a"}, {"zconf.h", "include/zconf.h"}, {"zlib.h", "include/zlib.h"},
      {"LICENSE", "licenses/zlib"}}},
    {"minigzip", "1.3.2", "zlib", "zlib", NULL, NULL, minigzip_files,
     {{"minigzip", "bin/minigzip"}, {"LICENSE", "licenses/minigzip"}}},
};
