#if __GNUC__ != 14 || __GNUC_MINOR__ != 4 || __cplusplus < 201703L
#error GCC 14.4 in C++17 mode is required
#endif
extern "C" int puts(const char *);
template<class... T> constexpr auto add(T... xs) { return (xs + ...); }
static_assert(add(20, 21, 1) == 42);
int main() {
    struct pair { int a, b; };
    volatile int x = 35;
    auto [a, b] = pair{x, 7};
    if (add(a, b) != 42) return 1;
    puts("GCC14_CXX_42");
}
