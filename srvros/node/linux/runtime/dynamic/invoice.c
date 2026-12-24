#include <node_api.h>

extern int price_cents(int units, int dollars, int cents);

static napi_value price(napi_env env, napi_callback_info info) {
    size_t argc = 3;
    napi_value args[3], result;
    int32_t n[3];
    if (napi_get_cb_info(env, info, &argc, args, NULL, NULL) != napi_ok || argc != 3)
        goto invalid;
    for (size_t i = 0; i < 3; i++) {
        if (napi_get_value_int32(env, args[i], &n[i]) != napi_ok ||
            n[i] < 0 || n[i] > (i == 2 ? 99 : 1000)) goto invalid;
    }
    if (napi_create_int32(env, price_cents(n[0], n[1], n[2]), &result) != napi_ok)
        return NULL;
    return result;
invalid:
    napi_throw_type_error(env, NULL, "Expected quantity, dollars and cents");
    return NULL;
}

NAPI_MODULE_INIT() {
    (void)exports;
    napi_value fn;
    if (napi_create_function(env, "price", NAPI_AUTO_LENGTH, price, NULL, &fn) != napi_ok)
        return NULL;
    return fn;
}
