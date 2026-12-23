#include <cstdio>
#include <vector>
#include "gnu.h"

int main() {
    std::vector<int> values;
    values.push_back(6);
    values.push_back(7);
    if (values[0] * values[1] != EXPECTED_RESULT) return 1;
    std::printf("GCC_GNU_CXX_OK\n");
    return 0;
}
