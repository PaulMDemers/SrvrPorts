#include <napi.h>
#include <algorithm>
#include <vector>

extern "C" size_t nearest_rank(size_t count, unsigned percent);

static Napi::Value summarize(const Napi::CallbackInfo& info) {
    auto env = info.Env();
    if (!info[0].IsTypedArray() ||
        info[0].As<Napi::TypedArray>().TypedArrayType() != napi_uint32_array) {
        Napi::TypeError::New(env, "Expected Uint32Array").ThrowAsJavaScriptException();
        return env.Undefined();
    }
    const auto input = info[0].As<Napi::Uint32Array>();
    const size_t count = input.ElementLength();
    if (!count) {
        Napi::RangeError::New(env, "Empty sample").ThrowAsJavaScriptException();
        return env.Undefined();
    }
    std::vector<uint32_t> times(input.Data(), input.Data() + count);
    std::sort(times.begin(), times.end());
    auto result = Napi::Object::New(env);
    for (const auto& [key, percent] : {std::pair{"p50", 50u}, std::pair{"p95", 95u}}) {
        result.Set(key, Napi::Number::New(env, times[nearest_rank(count, percent)]));
    }
    return result;
}

static Napi::Object init(Napi::Env env, Napi::Object exports) {
    exports.Set("summarize", Napi::Function::New(env, summarize));
    return exports;
}

NODE_API_MODULE(transit, init)
