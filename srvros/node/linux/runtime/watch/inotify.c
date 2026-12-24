// Return a native descriptor for Node's fs.readSync and fs.closeSync.
#include <node_api.h>
#include <sys/inotify.h>
#include <unistd.h>

static napi_value moves(napi_env env,napi_callback_info info) {
    napi_value arg,result;
    size_t argc=1,len;
    char path[1024];
    if(napi_get_cb_info(env,info,&argc,&arg,NULL,NULL)!=napi_ok || argc!=1 ||
       napi_get_value_string_utf8(env,arg,NULL,0,&len)!=napi_ok || len>=sizeof(path) ||
       napi_get_value_string_utf8(env,arg,path,sizeof(path),&len)!=napi_ok) {
        napi_throw_type_error(env,NULL,"Expected a directory path");
        return NULL;
    }
    int fd=inotify_init1(IN_NONBLOCK|IN_CLOEXEC);
    if(fd<0 || inotify_add_watch(fd,path,IN_ONLYDIR|IN_MOVE)<0 ||
       napi_create_int32(env,fd,&result)!=napi_ok) {
        if(fd>=0) close(fd);
        napi_throw_error(env,NULL,"Could not watch directory moves");
        return NULL;
    }
    return result;
}

NAPI_MODULE_INIT() {
    napi_value fn;
    if(napi_create_function(env,"moves",NAPI_AUTO_LENGTH,moves,NULL,&fn)!=napi_ok ||
       napi_set_named_property(env,exports,"moves",fn)!=napi_ok) return NULL;
    return exports;
}
