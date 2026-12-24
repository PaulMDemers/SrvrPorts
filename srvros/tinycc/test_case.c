/* TinyCC 0.9.27 can overlap locals between a break and a nested case. */
static int nested_case(int n)
{
    switch (n) {
    case 0:
        break;
    {
        int left, right;
    case 1:
        left = 41;
        right = n;
        return left + right;
    }
    }
    return 0;
}

int main(void)
{
    return nested_case(1) == 42 ? 0 : 1;
}
