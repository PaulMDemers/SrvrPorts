// Catch C++ exceptions inside the Node-API boundary. The shared library
// owns the actual price calculation and the per-thread quote sequence.
#include <node_api.h>
#include <stdexcept>

extern "C" {
int quote_total(int count, int cents);
int quote_cleanups();
extern thread_local int quote_sequence;
}

static napi_value quote(napi_env env, napi_callback_info info) {
    size_t argc = 2;
    napi_value args[2], result;
    int32_t count, cents;
    if (napi_get_cb_info(env, info, &argc, args, nullptr, nullptr) != napi_ok ||
        argc != 2 || napi_get_value_int32(env, args[0], &count) != napi_ok ||
        napi_get_value_int32(env, args[1], &cents) != napi_ok) {
        napi_throw_type_error(env, nullptr, "expected quantity and unit price");
        return nullptr;
    }
    try {
        int amount = quote_total(count, cents);
        if (napi_create_int32(env, amount, &result) == napi_ok) return result;
    } catch (const std::invalid_argument &error) {
        napi_throw_range_error(env, "ERR_QUANTITY", error.what());
    } catch (const std::overflow_error &error) {
        napi_throw_range_error(env, "ERR_OVERFLOW", error.what());
    } catch (...) {
        napi_throw_error(env, nullptr, "unexpected native error");
    }
    return nullptr;
}

static napi_value stats(napi_env env, napi_callback_info) {
    napi_value result, seq, drops;
    if (napi_create_object(env, &result) != napi_ok ||
        napi_create_int32(env, quote_sequence, &seq) != napi_ok ||
        napi_create_int32(env, quote_cleanups(), &drops) != napi_ok ||
        napi_set_named_property(env, result, "sequence", seq) != napi_ok ||
        napi_set_named_property(env, result, "cleanups", drops) != napi_ok)
        return nullptr;
    return result;
}

NAPI_MODULE_INIT() {
    napi_value price, counters;
    if (napi_create_function(env, "quote", NAPI_AUTO_LENGTH, quote, nullptr, &price) != napi_ok ||
        napi_create_function(env, "stats", NAPI_AUTO_LENGTH, stats, nullptr, &counters) != napi_ok ||
        napi_set_named_property(env, exports, "quote", price) != napi_ok ||
        napi_set_named_property(env, exports, "stats", counters) != napi_ok)
        return nullptr;
    return exports;
}
