#include <iostream>
#include <sstream>
#include <fstream>
#include <string>
#include <algorithm>
#include <vector>
#include <map>
#include <list>
#include <deque>
#include <set>

struct Item {
    explicit Item(int value) : number(value) {}
    Item(const Item& other) : number(other.number) { ++copies; }
    static unsigned copies;
    int number;
};

unsigned Item::copies = 0;

int main()
{
    const char bytes[] = {0, (char)0xff, 1};
    std::string binary(bytes, sizeof bytes);
    if (binary.size() != 3 || binary[1] != bytes[1] || binary[2] != 1) return 5;
    if (binary == std::string(3, (char)0)) return 6;
    if (std::string(bytes + 1, 2).size() != 2) return 7;
    std::string exact("12345678");
    const char *data = exact.data();
    if (data != exact.c_str() || data[8] != 0) return 8;
    exact = exact.c_str();
    if (exact != "12345678") return 11;
    exact.assign(exact.c_str() + 2);
    if (exact != "345678") return 12;
    Item item(42);
    std::vector<Item> records;
    records.insert(records.end(), &item, &item + 1);
    if (records.size() != 1 || records[0].number != 42) return 4;
    std::map<int, Item> objects;
    objects.insert(std::make_pair(1, item));
    Item::copies = 0;
    if (objects.find(1) == objects.end() || Item::copies) return 10;
    std::vector<int> v;
    v.push_back(7);
    v.push_back(6);
    std::sort(v.begin(), v.end());
    if (v[0] != 6 || v[1] != 7) return 1;
    std::list<int> ls(v.begin(), v.end());
    std::deque<int> dq;
    dq.push_back(ls.back());
    std::map<std::string, int> values;
    std::string key("UCLIBCXX");
    key += "_SMOKE_";
    values[key] = ls.front() * dq.front();
    std::set<std::string> keys;
    keys.insert(key);
    std::ostringstream out;
    out << *keys.begin() << values[key];
    if (out.str() != "UCLIBCXX_SMOKE_42") return 2;
    std::ifstream in("smoke.cpp");
    std::string line;
    std::getline(in, line);
    if (line != "#include <iostream>") return 3;
    while (in.get() != std::char_traits<char>::eof()) {}
    if (in || !in.eof() || !in.fail()) return 9;
    std::cout << out.str() << std::endl;
    return 0;
}
