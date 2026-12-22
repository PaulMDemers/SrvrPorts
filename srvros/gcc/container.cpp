#include <algorithm>
#include <cstdio>
#include <utility>
#include <vector>

int main() {
    std::vector<int> values;
    values.push_back(7);
    values.push_back(6);
    std::sort(values.begin(), values.end());
    std::pair<int, int> p(values[0], values[1]);
    if (p.first != 6 || p.second != 7) return 1;
    std::printf("CXX_VECTOR_%d\n", p.first * p.second);
    return 0;
}
