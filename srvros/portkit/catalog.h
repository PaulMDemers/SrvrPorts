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

static const struct source sqlite_files[] = {
    {"sqlite3.c", "9ac97192c93a6d9671d2ea667ba14e3c8fe3719a171afc5827c9d86d0278fc14"},
    {"sqlite3.h", "16d6e2f265fb13ece42329da39a865d4c540045b444d16b4bf9f7e1a7e39408f"},
    {"sqlite3ext.h", "ac9645e5c9ff0cf176efdd6e75cb5e98f46295d38e02db5c4d208826a39ab4be"},
    {"shell.c", "aff557a36b046f8c4a89bc30ecca7223934fbb47189e83b3c5c4271dfe2f5cab"},
    {NULL, NULL}
};

static const struct source lua_files[] = {
    {"lapi.c", "6afef609bc1d93280a1da898c82734b14ca94d98f72d786c397c5988e6cc6e98"},
    {"lapi.h", "9522209670086adfbb11379416078a7f4dafe154043e320cd435fa1811aaabfb"},
    {"lauxlib.c", "50ef12f21926fa3b80d1e9e611c5e4669012efe792b5a3515fd5a7ee1cc796e3"},
    {"lauxlib.h", "2d9e18e577a6062646268e7f7228264c28bd9b972c186e1af81b8357179c0ab4"},
    {"lbaselib.c", "5dc9a64468c1ac31e59066c7d3597eeb8ea4ac8fc19a257a74c431624300b487"},
    {"lcode.c", "2cf13c7f8205e9f07c2ccf1fedc3f0f0a05d238c194b176c72cc22b2cc96210e"},
    {"lcode.h", "c5ad73fb12fd3e9f6b6a5f37fea5b60e4c09f8a262e9ac3ca85e8e047f745cea"},
    {"lcorolib.c", "5408ccec737678d045d421f84a56e1ce03192a42c55440ffef07bec356aaec89"},
    {"lctype.c", "3e21ae6a8faab3ed470ae0de19360da6b4e21a0a0f8572f502f7e13d590186f8"},
    {"lctype.h", "c800311872ecba642f6d013b290eda83ba6cd8df8061e25cdca1dd4adcbed8b5"},
    {"ldblib.c", "349afd63c8be2cb8a522e4a04e9f444b65ed1fc7f4dabba5b4b61fd8c11d0c42"},
    {"ldebug.c", "06d065d1f26c29546cc74b61a50267cb70567ae538691f190bf15ca5cd29d308"},
    {"ldebug.h", "b0fd38f6461251ec481cf5633d622569cef939067e37cac23331d9f96b601702"},
    {"ldo.c", "ff588c58143d3dd75157004a5a785044beb9a6746378ccc6e46d4b3a303657c2"},
    {"ldo.h", "f150c09811f1d1f302dd9eafea36d4003a834c7af24fb6329b4e9a1970c3dfec"},
    {"ldump.c", "3c05402c5e282e06c2218f2469b1f38e1b84c783b9387aec7740c60b287d82c9"},
    {"lfunc.c", "38809428b76fafa79db9f65b7248cc0c02c9b696e7410fc4ab1699940768f1b2"},
    {"lfunc.h", "81dc02d55ae8000461ab90bb9689d2600ba51f2ea9ac9fb019386995c07e3e4a"},
    {"lgc.c", "bf28b521954d66ba02a49569c0f7bf37ebdd4f0a62fde4312284e817fb1e42fe"},
    {"lgc.h", "c83d3b8e31345c0aacd37442954a7f2434312ee48f98a8b9ae4fc8aad26d0c99"},
    {"linit.c", "3578568e27b9c1e2f4a7f9a53fdb4bc8ac095db75cc86e966bb1deec2792158e"},
    {"liolib.c", "bd3176d1c5d30d61fdfc2aa17d7af0819f2da51694942a24b6c185ef797f0060"},
    {"ljumptab.h", "6c3e9858b9dad03ccd61445ab0bff0eb6ddfa5e731e044f93350fe6c6b2ad8d5"},
    {"llex.c", "5cfbaabf3dc0d75835aaafc37fcd87a92f3dba451e002732747b602fda122958"},
    {"llex.h", "5ce0302528260ed6a40ec3ebf5e27d3bc108242d9dca57e8cdbe80fe34e13410"},
    {"llimits.h", "d588bdac3c8e1adc88df3dc92c950a1bfa29663d15f9221f58e2aa553b05a422"},
    {"lmathlib.c", "da5c7d74cffce22f0a9eb468e6e7e80b543ea6bec5c21aefb8cf285a3556722a"},
    {"lmem.c", "6154c2865bec97e61a92d8284be7e8ba21818f6edc95f5d72adb5dcf3e9532ca"},
    {"lmem.h", "8318a170a1d4bf21c3cb4deb1f8661f1dc7cf4eb688e4ec9a1e7ea16bfc3b5cf"},
    {"loadlib.c", "f21cafa3258669d6f8c4f09195c654a4a588ab402f5e976c731918658b747a5b"},
    {"lobject.c", "7a9748e38c52e45bc468cae74ccea08b98f8c53a523c1b0f9a117e5cf162c921"},
    {"lobject.h", "8539beae7dd9a08efc09b04d64c09663e9afc0f2ad342abc612bb000c0c9be70"},
    {"lopcodes.c", "bdc9d39fd8bf1a350c0249f726c5f61bef64b122b93a0fbc172b0328dc01f594"},
    {"lopcodes.h", "b3f511933be3039a4b92ba79601b2e5daf75b34f268bfc757adf3e24ea4f1ec9"},
    {"loslib.c", "474f2a3ee7ca8083e4552177da426ea159be82b4b34f3bd2151239810b57bb0e"},
    {"lparser.c", "c5507307586c1a2336a7722229f7b350ae9c548b854933b370ad150e9e6e7f84"},
    {"lparser.h", "68c34ef2d6e5a227f7cff18436a42c6739b1470ce12f059f168d9bb69fc8d49c"},
    {"lprefix.h", "626785d4eda75e9435f0ac21a780ae3b11f8b27dc36934e637a5c2305f906531"},
    {"lstate.c", "5b2003a6bd7c8d98af10f4851ced899581130d5ba9db831cedcc7ac53314e806"},
    {"lstate.h", "ac1f8464e0d0dc6c9d22220bc3b5ec682c91de81a661bfb5f971e22b8fce0a9a"},
    {"lstring.c", "b6162f3a65735a902911ffafcafe1db0994c3b0df441581dcbb04dca6bc0b71d"},
    {"lstring.h", "a8cb0d737276f6a41071a0776ee1d8aa13cf02fa7c79ea096d202b14ea792e31"},
    {"lstrlib.c", "3257cd857653560773947d70b65c8b8bf8ef43f920ed449587fa662224d859e1"},
    {"ltable.c", "27a711276b1e22aaea3b9182e2d17693f598cfe9bc7fd203c05d400df6673853"},
    {"ltable.h", "1c8736b87aa408ef2afebfe693f46ae5424d658d798fb2a8a88b6868cf5569b5"},
    {"ltablib.c", "3d430a6f9cde66d0b791444c6164e7559ccf62b7cdc3a6325882408c6806e26c"},
    {"ltm.c", "7cbe645ed7e1161d31eb32ea467d8220b592c0acfa6107f0194487f0ddbf954b"},
    {"ltm.h", "5b2f6e59951edeef6e71bebe5ac4351f4b3602ee0461729308b80dcee8cea910"},
    {"lua.c", "d2c482b9f389699ee6eb0018a20a2d7be66a94a26b2c8554725a79f846ca7596"},
    {"lua.h", "3b77329f9deed929a5cbe7a7d5fc81ebbb63fd869a49e0a9302fe9240caf1930"},
    {"luaconf.h", "af243c94bee6d2601383e8b65ed66a0d1b4ab3b7418ff903fcd0679912160e3a"},
    {"lualib.h", "4ea0f67d3e467f5d6a327616e22a3c2da8e03d47a3c3660916275f2842f521ea"},
    {"lundump.c", "7f7b078026e162161d402feba73a69cbe66a98558ec0745a445a595f42eac688"},
    {"lundump.h", "1137c0c9d8654ce223374d21c52a599fd1cc1ccb869801f87a27238a7bf55e8e"},
    {"lutf8lib.c", "ed24c3faa8abda78ee6df53f011475ab9565a2e3ace64e714bd412c90160742c"},
    {"lvm.c", "88b10a2f1f539cdfbefac818c64ceee59ac1b5f55038643637109a98834bb926"},
    {"lvm.h", "aba601b887236d5e135392e0c49370df3b5a9ac5c66ab2d44156b3244f2dcef3"},
    {"lzio.c", "fba61ceeeb257a3fe5f63310f21e14fc26c4be647583dcf8e74cbc7fb7e43e8a"},
    {"lzio.h", "9673f62eac2d0fe3010f9d23148be7b8113319fdf4c4490015cd9feae2ecaad4"},
    {"onelua.c", "9a8a39e031497b7260d3e47f51666d2e8c0670bfa910bffba06601b6c00867fa"},
    {NULL, NULL}
};

static const struct source dash_files[] = {
    {"tinycc/tcc-0.9.27.tar.bz2", "de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c"},
    {NULL, NULL}
};

static const struct source byacc_files[] = {
    {"LICENSE", "654a231fe9cd4d36e580214962fa777a1df0771d6889cfc74d19a3d414f14711"},
    {"VERSION", "d9ddc3b0ec7712e06f9afb099af7a288fb436cb2eebba44736a8d7ef68d01cc3"},
    {"closure.c", "8760b09f0f3ce27fb5a43951dee75c366615771de1a18a4681152dce3c7323ee"},
    {"defs.h", "8326e75a32d9b7f610c4f15666f1413b7591593d5f4193467dccdedcf5c29117"},
    {"error.c", "2499ab9402946538220f38af51d37c8f437e64de42ba3466b41a3266ae73eaf3"},
    {"graph.c", "f84c90206c577b0e1a38d0e233f7b0622045af8d8f2a59b54eb4075751c04c46"},
    {"lalr.c", "d7976c3d362c24cbe6d8e195ae620e03a85be64323479c9aa7de456463bc53aa"},
    {"lr0.c", "9ddef0f34eb5ae9d39351379596245874ed63a050b670fb5ed21dabf9e9fb813"},
    {"main.c", "b33a877caf932f4620af0711aafb75a0d5f4f2df1a7f6050e6a9e1a6984c26db"},
    {"mkpar.c", "05e1b5c08032276ee2dcef62e52fa07486814bdcaad1b50ab79f6ce2e90fa88d"},
    {"mstring.c", "aa116f6a1a2d04ec66e9b3713613896fa0ef6041138d1e19914cc6f7e24e7a59"},
    {"output.c", "2cbb2b65d64feda49070d3959dcfa423b07116058bfde80632398f080b29fbbd"},
    {"reader.c", "40800841321d65041986833b5fa082dd693a74a55067b5521a6abd3dea2bdb43"},
    {"symtab.c", "e5c4f2af252ea0c41789c21e40c677ca9feb349f9c62658e3ae3bf127bbad393"},
    {"verbose.c", "393bbf03dbf338cdbcc241f77e3051f2eacafbfc4bcf08032ee64b1cd42a219c"},
    {"warshall.c", "a67c4c907c8d8c9819e9aab591b7fc61f2956a727b88a5cfa5545543130d9f66"},
    {"yaccpar.c", "16745c74eb95020132fdc1dad06dfe763bed8ef380eb58c8cb86d292b8866881"},
    {NULL, NULL}
};

static const struct source awk_files[] = {
    {"LICENSE", "200230e6fbeee50b17faec485fe3018dac0d224e02ef5eda6ed65e4c809d933b"},
    {"awk.h", "f86da3c2f83adf8632629db3a3a84e2c2ec37bc1ad72951128e3f2c09d8e3aef"},
    {"awkgram.y", "452c57bb2c797ab4acb6972048e883db47e9c52268dc17c984374823ed73e079"},
    {"b.c", "aa04c712f90e9b4a51f14605edb95a9981488f52693edf27172ea3a30344716f"},
    {"lex.c", "a647150d9c65ce5ca8b797702717f3c72b783a581b0e7cd7539c3b6c54049186"},
    {"lib.c", "ee6e8bab1e8dbb9e6937d8b349d23d2db53aa5ddb502c5f32f798da86d310dad"},
    {"main.c", "e49a0863abb11c88bd3a0485212fc39d12fe85a8b0640449ea930d9de53ebc41"},
    {"maketab.c", "f74dada43c14a559ade42374438fc4512f831d23266c4da01ac2a78fc18748e9"},
    {"parse.c", "7fc9b7167d908bdd52bdb3dae87e734047abce639e44c91a8c80776b00c79ce8"},
    {"proto.h", "4906218fb7061ab7baf98bf17ea3b70938e3471f1af886cc9cf9530d08400937"},
    {"run.c", "a7df9737bff399a4323dc350631f52ec9a734f6bce2aeb9ff1b58ff25cf71226"},
    {"tran.c", "ba008482675fd75fbb3c2b92ea27c672d0bce2584b3067ccf1600a4913da8e8c"},
    {NULL, NULL}
};

static const struct source jq_files[] = {
    {"AUTHORS", "0f1eab8760d70368581eb93b12fb8311faef2208b4fbfea68eea08625220f034"},
    {"COPYING", "ad2b4a266b2268939c1446979759706077421cf906a203aa188c6f396e8cfd74"},
    {"src/builtin.c", "0a29617dbf74a6fdabf644f5da82269113fef69bb46efaa3b232515d90305342"},
    {"src/builtin.h", "8209acae8137d401e646a509c5c21481547de06b39b8d0597285fe56b2701354"},
    {"src/builtin.jq", "b8a5fd9579be9b51c9a04e6620f8c1655539aa57eea33a84e202a8dea401f2a4"},
    {"src/bytecode.c", "240d60fd0a62588066e13eb7e2961ce341338a33aea14c2e4b91c5be90d2e8bb"},
    {"src/bytecode.h", "503a25b451dd8f5881e3aaf4d60af65f0aae2b2cba69a48ea61be386f5aea2dc"},
    {"src/compile.c", "4ac446f5e38ad723e83cf763a9b7841a38ffdbf995dcf176e69d31ea6eaaa8c8"},
    {"src/compile.h", "77080169fa80ca9bdd6ab26f781a6b643258870534cbddf59d52ab792085c335"},
    {"src/exec_stack.h", "08092864ce27c09ceb3788813a3d9c056aa9130eb513558e30865356a8d7c9a8"},
    {"src/execute.c", "8069c06b05f5220a705977f612ae79557e272fba22bd4fc92e69e35a04ad5a16"},
    {"src/jq.h", "976689e8c3dc0b4b7d7bba50dc560277c638694681a356be61ae93787b335f8d"},
    {"src/jq_parser.h", "c1913f6d74642ae91113653acb3defbd46482f708a80c309f98a7cb1e44f0483"},
    {"src/jq_test.c", "97977a8e8672e2d8c04b02b73aec0f39e390ec09ffc6e16ad32651c8c8b90598"},
    {"src/jv.c", "a40433614bcf7e344a4256c4aaab7acd4ff3fd09b04e3caefd4e3eb102cbacc2"},
    {"src/jv.h", "5b3cfa6962768d38a2f205fb51ff3a01aac2a4e5b4136f80fbe795b1e70bc46f"},
    {"src/jv_alloc.c", "5d12924a46e282ea034971432e4598ed249ebf94079750355f97b8daa3db5e59"},
    {"src/jv_alloc.h", "f81b21241419331ecbf5ea4298a8947fed87931395641071cbd9694f714d058b"},
    {"src/jv_aux.c", "fb7a4fff8f89ba06e8b9bab4c8047e5f118d971d790060388e028811f6d42cb2"},
    {"src/jv_dtoa.c", "93512a115bb86140a378c118d832d6b35f03d93e50d350500edb213502440f0f"},
    {"src/jv_dtoa.h", "e78b44bc56f0e9b3c65acd8703b5e0a20dad2b497a15fa2daee08c9472b4d72b"},
    {"src/jv_dtoa_tsd.c", "8da8837721354c03555b7a13f3f4cf62849a6d0995eb5c2dd83b831f5f5e3afb"},
    {"src/jv_dtoa_tsd.h", "48b40d50f36e6aa75ac4cd1b76639b0fb1f0b284ebd21098d91deb62a4bbd76d"},
    {"src/jv_file.c", "8477300403e71ca87b65b8fcd340d63f2a35e8a0498157bde70edc5c26ac2d4c"},
    {"src/jv_parse.c", "3ba36daee76f99543761f1fe6a6f1d261e6ecfecb8578136cd32c76d093ff40b"},
    {"src/jv_print.c", "fc5e327477da85691f79c186507da754b520c77883f8da31a2d8ed63a0a51b45"},
    {"src/jv_private.h", "b83327d46a5707bda1b301af4a45fde67963046977bc9843dd4a73bdca8a6563"},
    {"src/jv_thread.h", "a9f8457779813b8766fe72a34d6e2a3e8f11052eaf08bdfe8f3efafff36eb525"},
    {"src/jv_unicode.c", "680110a66a1a119c0a15cbd4a5fb91e9a060c9a33ff23745f33fd188c3a46462"},
    {"src/jv_unicode.h", "67f29a42aaa62604633007058e5e3d1169b36166cbba32e9bc200e6e9fd16a0a"},
    {"src/jv_utf8_tables.h", "c46c76aada9e0bd7e48f9daa427ae51ee6688e32872aa61ae624e8d2524108d6"},
    {"src/lexer.c", "570d924dc17f65721fb3e3eaeb880bdf753abc1de07470186b8a2907fed9d2ea"},
    {"src/lexer.h", "2fb94bb1459a1f0de66023a7ffd3543849845acca9fa571cee4cb5487d742426"},
    {"src/libm.h", "13aaee9c9537fdd2acf1105f3bc7de86b953ae4a77bd7a04b07d2ad84ea7e95d"},
    {"src/linker.c", "07592a2aca011fa0ec6c0be9ea2cb280e74cc9db325c15a3688674828bc25c63"},
    {"src/linker.h", "08f1df5fcf23171036d0f9636697ed03eb2d5b8feebe743a765732f676effa68"},
    {"src/locfile.c", "0ef8cad81d328b679be805696af0fefcce43e95e231e95b34b6dd8ff5b64f91d"},
    {"src/locfile.h", "0cbf98475507e3bb0524c045bb4fe48bb6b2ef5ef9b88840f58ce935c04c0bc2"},
    {"src/main.c", "95606b9e1ae2d29258d153c97c188d59a0ea0b026fedd707022ca13bfa4f5e86"},
    {"src/opcode_list.h", "07fe179fcf4d177a94f08f5fb4e56b077eb98833d0c98aff15970c4ab69542bc"},
    {"src/parser.c", "1a619d4a8e7c46d286165b44f7d380d234eebe61d45bedc0d4f06a00714fd4a9"},
    {"src/parser.h", "a8a32cd4da1ce205cc8ba03001db1709791634015c51736c6e49d1aa80078b9e"},
    {"src/util.c", "1f413a1ffeb9194f246f7d9079169d41126686ca212d7b262a1d7b8cf783be06"},
    {"src/util.h", "fd8adf652fb1c09a3b14354124909384dea01637182cfcfdb3f471a960b9414b"},
    {"vendor/decNumber/decContext.c", "fd3cb9f0fd775949f7c2d018ba6c6a2cc483198c2b9340c8608d2bb2817d3521"},
    {"vendor/decNumber/decContext.h", "24e56975f89adbe1558042a735387c7ecf8493fb72ca2b24de51afd2e421053a"},
    {"vendor/decNumber/decNumber.c", "906dbffecf2c7007127557421cf4e1625c6060d6d3b362cef5afcea1f954c493"},
    {"vendor/decNumber/decNumber.h", "0f7a9b64736350bb7ae581803b2b580ed0bdb42a4daefc2f8e0b82b94cad4d3c"},
    {"vendor/decNumber/decNumberLocal.h", "fb17acfdd8b07a4023e6eb3a31c053864e3f45a1d0d3a689df75dcec55fd5398"},
    {NULL, NULL}
};

/* Compact product lists and out-of-line manifests use the same terminator. */
#define PRODUCTS(...) (const struct product[]) {__VA_ARGS__, {NULL, NULL}}
static const struct product python3_products[] = {
#include "../python3/live.install"
    {NULL, NULL}
};
static const struct product meson_products[] = {
#include "../meson/live.install"
    {NULL, NULL}
};
static const struct product perl_products[] = {
#include "../perl/live.install"
    {NULL, NULL}
};
static const struct product autoconf_products[] = {
#include "../autoconf/live.install"
    {NULL, NULL}
};
static const struct product automake_products[] = {
#include "../automake/live.install"
    {NULL, NULL}
};
static const struct source gcc_files[] = {
    {"gcc/gcc-g++-4.2.4.tar.bz2", "afdb525e6c93aed4da2ee19b9e4e4896cf6f1a7590621cce640f6310d98c083f"},
    {"srvros/gcc/x86-64.tar.xz", "a08a454528e4ceb545581208fee6f956ae8e5ac56dc4749f3df8014b79e8f213"},
    {NULL, NULL}
};
static const struct product gcc_products[] = {
#include "../gcc/live.install"
    {NULL, NULL}
};
static const struct source uclibcxx_files[] = {
    {"uclibcxx/GPL-2", "edaef632cbb643e4e7a221717a6c441a4c1a7c918e6e4d56debc3d8739b233f6"},
    {"uclibcxx/LGPL-2.1", "20e50fe7aae3e56378ebf0417d9de904f55a0e61e4df315333e632a4d3555d95"},
    {NULL, NULL}
};
static const struct product uclibcxx_products[] = {
#include "../uclibcxx/live.install"
    {NULL, NULL}
};
static const struct product ninja_products[] = {
#include "../ninja/live.install"
    {NULL, NULL}
};
static const struct product cmake_products[] = {
#include "../cmake/live.install"
    {NULL, NULL}
};
static const struct source git_files[] = {
    {"git-2.56.1.tar.xz", "f0b0bf89264b9bd2e1c640363e7529643989da76281600473c50745cd34a607f"},
    {NULL, NULL}
};
static const struct package catalog[] = {
    {"git", "2.56.1.srvros", "zlib", "git", NULL, NULL, git_files,
     PRODUCTS({"system/git/git", "bin/git"}, {"system/git/COPYING", "licenses/git"},
      {"system/git/sha1dc/LICENSE.txt", "licenses/git.sha1dc"}, {"system/curl/COPYING", "licenses/git.curl"},
      {"system/mbedtls/LICENSE", "licenses/git.mbedtls"}), NULL, NULL},
    {"cmake", "2.8.12.2", "uclibcxx", "cmake", "cmake-2.8.12.2.tar.gz",
     "8c6574e9afabcb9fc66f463bb1f2f051958d86c85c37fccf067eb1a44a120e5e", NULL,
     cmake_products, NULL, NULL},
    {"ninja", "1.7.2", "uclibcxx", "ninja", "ninja-1.7.2.tar.gz",
     "2edda0a5421ace3cf428309211270772dd35a91af60c96f93f90df6bc41b16d9", NULL,
     ninja_products, NULL, NULL},
    {"uclibcxx", "0.2.5", "gcc", "uclibcxx", "uClibc++-0.2.5.tar.xz",
     "596fb9ed7295564ce4c70ae6076a18f92e72f70310d70c98520bbca85c77895a", uclibcxx_files,
     uclibcxx_products, NULL, NULL},
    {"gcc", "4.2.4", "python3", "gcc", "gcc-core-4.2.4.tar.bz2",
     "cfc9e7e14966097d24d510cfd905515e8f7464ab5379a50698ae3d88e1f7a532", gcc_files,
     gcc_products, NULL, NULL},
    {"automake", "1.17", "autoconf", "automake", "automake-1.17.tar.xz",
     "8920c1fc411e13b90bf704ef9db6f29d540e76d232cb3b2c9f4dc4cc599bd990", NULL,
     automake_products, NULL, NULL},
    {"autoconf", "2.72", "perl m4 awk", "autoconf", "autoconf-2.72.tar.gz",
     "afb181a76e1ee72832f6581c0eddf8df032b83e2e0239ef79ebedc4467d92d6e", NULL,
     autoconf_products, NULL, NULL},
    {"perl", "5.38.5", "dash sed", "perl", "perl-5.38.5.tar.xz",
     "293efd3c7d100c470624a56a18f85fd656207bf124460e76709d94b8bae14422", NULL,
     perl_products, NULL, NULL},
    {"python3", "3.10.19", "sqlite zlib", "python3", "Python-3.10.19.tar.xz",
     "c8f4a596572201d81dd7df91f70e177e19a70f1d489968b54b5fbbf29a97c076", NULL,
     python3_products, NULL, NULL},
    {"meson", "0.44.1", "python3 samurai", "meson", "meson-0.44.1.tar.gz",
     "b060d8115be24d89675b9e0ab7278b970088c48c12a450b30d0d3005d58bc13c", NULL,
     meson_products, NULL, NULL},
    {"gdb", "7.6.2", NULL, "gdb", "gdb-7.6.2.tar.bz2",
     "2f6a0e2ce1c66c9dedeb7f58a8d1298ad602ddcdaf15d23104e1f7832b96d0e8", NULL,
     PRODUCTS({"bin/gdb", "bin/gdb"}, {"COPYING", "licenses/gdb"},
      {"COPYING3", "licenses/gdb.GPLv3"}, {"COPYING.LIB", "licenses/gdb.LGPL"},
      {"COPYING3.LIB", "licenses/gdb.LGPLv3"}), NULL, NULL},
    {"byacc", "20260126", NULL, "byacc", NULL, NULL, byacc_files,
     PRODUCTS({"byacc", "bin/byacc"}, {"LICENSE", "licenses/byacc"}), NULL, NULL},
    {"awk", "20260426", "byacc", "awk", NULL, NULL, awk_files,
     PRODUCTS({"awk", "bin/awk"}, {"LICENSE", "licenses/awk"}), NULL, NULL},
    {"jq", "1.8.2", NULL, "jq", NULL, NULL, jq_files,
     PRODUCTS({"jq", "bin/jq"}, {"COPYING", "licenses/jq"}, {"AUTHORS", "licenses/jq.authors"}), NULL, NULL},
    {"bison", "3.0.5", "m4", "bison", "bison-3.0.5.tar.gz",
     "cd399d2bee33afa712bac4b1f4434e20379e9b4099bce47189e09a7675a2d566", NULL,
     PRODUCTS({"bison", "bin/bison"}, {"COPYING", "licenses/bison"},
      {"data/bison.m4", "share/bison/bison.m4"},
      {"data/c-like.m4", "share/bison/c-like.m4"},
      {"data/c-skel.m4", "share/bison/c-skel.m4"},
      {"data/c.m4", "share/bison/c.m4"},
      {"data/glr.c", "share/bison/glr.c"},
      {"data/yacc.c", "share/bison/yacc.c"},
      {"data/m4sugar/m4sugar.m4", "share/bison/m4sugar/m4sugar.m4"},
      {"data/m4sugar/foreach.m4", "share/bison/m4sugar/foreach.m4"}), NULL, NULL},
    {"lua", "5.4.8", NULL, "lua", NULL, NULL, lua_files,
     PRODUCTS({"lua", "bin/lua"}, {"liblua.a", "lib/liblua.a"}, {"lua.h", "include/lua.h"},
      {"luaconf.h", "include/luaconf.h"}, {"lauxlib.h", "include/lauxlib.h"},
      {"lualib.h", "include/lualib.h"}, {"lua.h", "licenses/lua"}), NULL, NULL},
    {"dash", "0.5.12", NULL, "dash", "dash-0.5.12.tar.gz",
     "6a474ac46e8b0b32916c4c60df694c82058d3297d8b385b74508030ca4a8f28a", dash_files,
     PRODUCTS({"src/dash", "bin/dash"}, {"COPYING", "licenses/dash"},
      {"helper/COPYING", "licenses/dash.tcc"}), NULL, NULL},
    {"nano", "8.4", NULL, "nano", "nano-8.4.tar.xz",
     "5ad29222bbd55624d87ea677928b3106a743114d6c6f9b41f36c97be2a8e628d", NULL,
     PRODUCTS({"src/nano", "bin/nano"}, {"COPYING", "licenses/nano"}), NULL, NULL},
    {"sed", "4.1.5", NULL, "sed", "sed-4.1.5.tar.gz",
     "be955bef7a81d69222e929689e0de0ecf64c13dc5b15b2ee5696d5ef66fdeec0", NULL,
     PRODUCTS({"sed/sed", "bin/sed"}, {"COPYING", "licenses/sed"}), NULL, NULL},
    {"sqlite", "3.53.1", NULL, "sqlite", NULL, NULL, sqlite_files,
     PRODUCTS({"sqlite3", "bin/sqlite3"}, {"libsqlite3.a", "lib/libsqlite3.a"},
      {"sqlite3.h", "include/sqlite3.h"}, {"sqlite3ext.h", "include/sqlite3ext.h"}), NULL, NULL},
    {"binutils", "2.24", NULL, NULL, "binutils-2.24.tar.bz2",
     "e5e8c5be9664e7f7f96e0d09919110ab5ad597794f5b1809871177a0f0f14137", NULL,
     PRODUCTS({"bin/gas", "bin/gas"}, {"bin/gld", "bin/gld"}, {"bin/addr2line", "bin/addr2line"},
      {"bin/c++filt", "bin/c++filt"}, {"COPYING", "licenses/binutils"},
      {"COPYING3", "licenses/binutils.GPLv3"}, {"COPYING.LIB", "licenses/binutils.LGPL"},
      {"COPYING3.LIB", "licenses/binutils.LGPLv3"}),
     "https://ftp.gnu.org/gnu/binutils", "22716802"},
    {"muon", "0.7.1", "samurai", NULL, "0.7.1.tar.gz",
     "967a99ade648a850807d5637c80d55043ded34556e9dcbfec8736d6de52f96c5", NULL,
     PRODUCTS({"muon", "bin/muon"}, {"LICENSES/GPL-3.0-only.txt", "licenses/muon"},
      {"LICENSES/MIT.txt", "licenses/muon.MIT"}, {"LICENSES/Apache-2.0.txt", "licenses/muon.Apache"},
      {"LICENSES/Python-2.0.txt", "licenses/muon.Python"}, {"LICENSES/Unlicense.txt", "licenses/muon.Unlicense"}),
     "https://github.com/muon-build/muon/archive/refs/tags", "671416"},
    {"bash", "5.3", NULL, NULL, "bash-5.3.tar.gz",
     "0d5cd86965f869a26cf64f4b71be7b96f90a3ba8b3d74e27e8e9d9d5550f31ba", NULL,
     PRODUCTS({"bash", "bin/bash"}, {"COPYING", "licenses/bash"}),
     "https://ftp.gnu.org/gnu/bash", "11355854"},
    {"bsdtar", "3.8.12", "zlib", NULL, "libarchive-3.8.12.tar.xz",
     "eee4c0cd98fd69ca77fa1d8aaca8fc5ecbb93551f3f577ab4fa81cee86faa950", NULL,
     PRODUCTS({"bsdtar", "bin/bsdtar"}, {"COPYING", "licenses/bsdtar"}),
     "https://www.libarchive.org/downloads", "6834248"},
    {"gmp", "6.3.0", NULL, NULL, "gmp-6.3.0.tar.xz",
     "a3c2b80201b89e68616f4ad30bc66aee4927c3ce50e33929ca819d5c43538898", NULL,
     PRODUCTS({"libgmp.a", "lib/libgmp.a"}, {"gmp.h", "include/gmp.h"},
      {"COPYING", "licenses/gmp"}, {"COPYING.LESSERv3", "licenses/gmp.LGPLv3"},
      {"COPYINGv2", "licenses/gmp.GPLv2"}, {"COPYINGv3", "licenses/gmp.GPLv3"}),
     "https://ftp.gnu.org/gnu/gmp", "2094196"},
    {"mpfr", "4.2.2", "gmp", NULL, "mpfr-4.2.2.tar.xz",
     "b67ba0383ef7e8a8563734e2e889ef5ec3c3b898a01d00fa0a6869ad81c6ce01", NULL,
     PRODUCTS({"libmpfr.a", "lib/libmpfr.a"}, {"src/mpfr.h", "include/mpfr.h"},
      {"src/mpf2mpfr.h", "include/mpf2mpfr.h"}, {"COPYING", "licenses/mpfr"},
      {"COPYING.LESSER", "licenses/mpfr.LGPL"}),
     "https://ftp.gnu.org/gnu/mpfr", "1505596"},
    {"mpc", "1.3.1", "mpfr", NULL, "mpc-1.3.1.tar.gz",
     "ab642492f5cf882b74aa0cb730cd410a81edcdbec895183ce930e706c1c759b8", NULL,
     PRODUCTS({"libmpc.a", "lib/libmpc.a"}, {"src/mpc.h", "include/mpc.h"},
      {"COPYING.LESSER", "licenses/mpc.LGPL"}),
     "https://ftp.gnu.org/gnu/mpc", "773573"},
    {"m4", "1.4.6", NULL, "m4", "m4-1.4.6.tar.gz",
     "130402a5751721771a3f3d5a71189ae744df9deb3f9988e15087c8b16a135310", NULL,
     PRODUCTS({"src/m4", "bin/m4"}, {"COPYING", "licenses/m4"}), NULL, NULL},
    {"flex", "2.6.4", "m4", "flex", "flex-2.6.4.tar.gz",
     "e87aae032bf07c26f85ac0ed3250998c37621d95f8bd748b31f15b33c45ee995", NULL,
     PRODUCTS({"src/flex", "bin/flex"}, {"COPYING", "licenses/flex"}), NULL, NULL},
    {"samurai", "1.3", NULL, "samurai", "samurai-1.3.tar.gz",
     "1bc020a9e133432df51911ac71cc34322f828934d9a2282ba2916d88c15976af", NULL,
     PRODUCTS({"samu", "bin/samu"}, {"LICENSE", "licenses/samurai"}), NULL, NULL},
    {"pkgconf", "2.5.1", NULL, "pkgconf", "pkgconf-2.5.1.tar.xz",
     "cd05c9589b9f86ecf044c10a2269822bc9eb001eced2582cfffd658b0a50c243", NULL,
     PRODUCTS({"pkgconf", "bin/pkgconf"}, {"pkg-config", "bin/pkg-config"},
      {"COPYING", "licenses/pkgconf"}), NULL, NULL},
    {"zlib", "1.3.2", NULL, "zlib", NULL, NULL, zlib_files,
     PRODUCTS({"libz.a", "lib/libz.a"}, {"zconf.h", "include/zconf.h"}, {"zlib.h", "include/zlib.h"},
      {"LICENSE", "licenses/zlib"}), NULL, NULL},
    {"minigzip", "1.3.2", "zlib", "zlib", NULL, NULL, minigzip_files,
     PRODUCTS({"minigzip", "bin/minigzip"}, {"LICENSE", "licenses/minigzip"}), NULL, NULL},
};
