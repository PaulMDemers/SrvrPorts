// Check the newer standard headers together with the compiled runtime.
#include <bit>
#include <chrono>
#include <cwchar>
#include <sstream>
#include <expected>
#include <format>
#include <iostream>
#include <ranges>
#include <span>
#include <string>
#include <vector>

int main() {
    std::vector<unsigned> values{1, 2, 3, 4};
    auto even = std::span(values) | std::views::filter([](unsigned x) { return x % 2 == 0; });
    std::expected<int, std::string> total{0};
    for (auto n : even) *total += std::popcount(n);
    auto text = std::format("value {:04}", *total);
    if (text != "value 0002") return 1;
    using namespace std::chrono;
    constexpr year_month_day day = 2026y/December/24;
    if (year_month_day(sys_days(day) + days(8)) != 2027y/January/1) return 2;
    wchar_t buffer[32], key[6];
    int number = 0;
    if (std::swprintf(buffer, 32, L"%ls %d", L"value", 42) != 8 ||
        std::swscanf(buffer, L"%5ls %d", key, &number) != 2 ||
        std::wstring(key) != L"value" || number != 42) return 3;
    std::wostringstream wide;
    wide << key << L" " << number;
    if (wide.str() != buffer) return 4;
    std::cout << "GCC14_WIDE_OK" << std::endl;
    std::cout << "GCC14_CXX23_OK" << std::endl;
}
