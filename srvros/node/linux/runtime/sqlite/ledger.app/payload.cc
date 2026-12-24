// Compress and restore bounded SQLite BLOBs with the guest-built library.
#include <node_api.h>
#include <zlib.h>
#include <vector>

namespace {
constexpr size_t limit = 1024 * 1024;

napi_value transform(napi_env env, napi_callback_info info) {
    napi_value args[2], result;
    size_t argc = 2, length;
    napi_typedarray_type kind;
    void *input, *mode;
    if (napi_get_cb_info(env, info, &argc, args, nullptr, &mode) != napi_ok ||
        !argc || napi_get_typedarray_info(env, args[0], &kind, &length,
                                         &input, nullptr, nullptr) != napi_ok ||
        kind != napi_uint8_array || !length || length > compressBound(limit)) {
        napi_throw_type_error(env, nullptr, "Expected a nonempty byte array");
        return nullptr;
    }
    double expected;
    const bool expand = mode != nullptr;
    if (expand && (argc < 2 || napi_get_value_double(env, args[1], &expected) != napi_ok ||
                   !(expected >= 1 && expected <= limit) || expected != static_cast<size_t>(expected))) {
        napi_throw_range_error(env, nullptr, "Invalid original size");
        return nullptr;
    }
    if (!expand && length > limit) {
        napi_throw_range_error(env, nullptr, "Record exceeds 1 MiB");
        return nullptr;
    }
    uLongf size = expand ? static_cast<uLongf>(expected) : compressBound(length);
    std::vector<Bytef> output(size);
    auto data = static_cast<const Bytef*>(input);
    uLong used = length;
    int rc = expand ? uncompress2(output.data(), &size, data, &used)
                    : compress2(output.data(), &size, data, length, Z_BEST_SPEED);
    if (rc != Z_OK || (expand && (size != expected || used != length))) {
        napi_throw_error(env, nullptr, "Invalid compressed record");
        return nullptr;
    }
    if (napi_create_buffer_copy(env, size, output.data(), nullptr, &result) != napi_ok) {
        napi_throw_error(env, nullptr, "Cannot allocate output buffer");
        return nullptr;
    }
    return result;
}
}  // namespace

NAPI_MODULE_INIT() {
    static int expand;
    napi_property_descriptor methods[] = {
        {"pack", nullptr, transform, nullptr, nullptr, nullptr, napi_default, nullptr},
        {"unpack", nullptr, transform, nullptr, nullptr, nullptr, napi_default, &expand},
    };
    if (napi_define_properties(env, exports, 2, methods) != napi_ok) return nullptr;
    return exports;
}
