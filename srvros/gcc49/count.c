/* The GCC 4.2 x86 backend lowers __builtin_popcountl to this libgcc call. */
int __popcountdi2(unsigned long bits)
{
    int count = 0;
    while (bits) {
        bits &= bits - 1;
        ++count;
    }
    return count;
}
