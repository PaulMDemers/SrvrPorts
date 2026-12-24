# Run after the native network SDK build. Use the same pinned release as libcurl.
set -e
case "x$1" in
xonboard)
    cd /build/sdk/system/curl/src
    library=..
    tls=../../mbedtls
    adapter=../main.c
    command=../curl
    ;;
x)
    /build/unpack --strip-components=1 --subtree=src /out/ports/upstream/curl/curl-8.24.0.tar.xz /build/curl-src
    cd /build/curl-src/src
    library=../../sdk/system/curl
    tls=../../sdk/system/mbedtls
    adapter=/out/ports/srvros/curl/cli/main.c
    command=/build/curl
    ;;
*) exit 2 ;;
esac
cc=/build/sdk/net/cc
$cc -DHAVE_CONFIG_H -DCURL_STATICLIB -I. -I$library/include -I$library/lib -r -o a.o config2setopts.c slist_wc.c terminal.c tool_cb_dbg.c tool_cb_hdr.c tool_cb_prg.c
$cc -DHAVE_CONFIG_H -DCURL_STATICLIB -I. -I$library/include -I$library/lib -r -o b.o tool_cb_rea.c tool_cb_see.c tool_cb_soc.c tool_cb_wrt.c tool_cfgable.c tool_dirhie.c
$cc -DHAVE_CONFIG_H -DCURL_STATICLIB -I. -I$library/include -I$library/lib -r -o c.o tool_doswin.c tool_easysrc.c tool_filetime.c tool_findfile.c tool_formparse.c tool_getparam.c
$cc -DHAVE_CONFIG_H -DCURL_STATICLIB -I. -I$library/include -I$library/lib -DHAVE_TERMIOS_H -r -o d.o tool_getpass.c tool_help.c tool_helpers.c tool_ipfs.c tool_libinfo.c tool_listhelp.c
$cc -DHAVE_CONFIG_H -DCURL_STATICLIB -I. -I$library/include -I$library/lib -Dmain=curl_main -r -o e.o tool_main.c tool_msgs.c tool_operate.c tool_operhlp.c tool_paramhlp.c tool_parsecfg.c
$cc -DHAVE_CONFIG_H -DCURL_STATICLIB -I. -I$library/include -I$library/lib -r -o f.o tool_progress.c tool_setopt.c tool_ssls.c tool_stderr.c tool_urlglob.c tool_util.c
$cc -DHAVE_CONFIG_H -DCURL_STATICLIB -I. -I$library/include -I$library/lib -r -o g.o tool_vms.c tool_writeout.c tool_writeout_json.c tool_xattr.c var.c toolx/tool_time.c
$cc -r -o cli.o a.o b.o c.o d.o e.o f.o g.o
$cc -o $command $adapter cli.o $library/libcurl.a $tls/libmbedtls.a $tls/libmbedx509.a $tls/libmbedcrypto.a
$command -q --version
