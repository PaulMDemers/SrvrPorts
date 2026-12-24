#include <node_api.h>
#include <stdio.h>
#include "feed.h"

static napi_value summarize(napi_env env, napi_callback_info info) {
    size_t argc = 1, length;
    napi_value input, result;
    void* data;
    if (napi_get_cb_info(env, info, &argc, &input, NULL, NULL) != napi_ok ||
        argc != 1 || napi_get_buffer_info(env, input, &data, &length) != napi_ok) {
        napi_throw_type_error(env, NULL, "Expected a Buffer");
        return NULL;
    }
    char line[96];
    int n = snprintf(line, sizeof(line), "%lu records, %lu bytes",
                     (unsigned long)count_records(data, length), (unsigned long)length);
    if (n < 0 || (size_t)n >= sizeof(line) ||
        napi_create_string_utf8(env, line, (size_t)n, &result) != napi_ok) {
        napi_throw_error(env, NULL, "Cannot format feed summary");
        return NULL;
    }
    return result;
}

NAPI_MODULE_INIT() {
    napi_value fn;
    if (napi_create_function(env, "summarize", NAPI_AUTO_LENGTH, summarize, NULL, &fn) != napi_ok)
        return NULL;
    return fn;
}
