// Sum one column of shipment weights. The addon receives a Uint32Array
// and returns a double so a lane total can exceed a single 32-bit input.
#include <node_api.h>

static napi_value total(napi_env env, napi_callback_info info) {
    napi_value arg, result;
    size_t argc = 1, length;
    napi_typedarray_type type;
    void* data;
    if (napi_get_cb_info(env, info, &argc, &arg, NULL, NULL) != napi_ok ||
        argc != 1 ||
        napi_get_typedarray_info(env, arg, &type, &length, &data, NULL, NULL) != napi_ok ||
        type != napi_uint32_array) {
        napi_throw_type_error(env, NULL, "Expected Uint32Array");
        return NULL;
    }
    double sum = 0;
    for (size_t i = 0; i < length; i++) sum += ((uint32_t*)data)[i];
    if (napi_create_double(env, sum, &result) != napi_ok) return NULL;
    return result;
}

NAPI_MODULE_INIT() {
    napi_value fn;
    if (napi_create_function(env, "total", NAPI_AUTO_LENGTH, total, NULL, &fn) != napi_ok ||
        napi_set_named_property(env, exports, "total", fn) != napi_ok)
        return NULL;
    return exports;
}
