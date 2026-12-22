#include <stdint.h>
uint64_t efi_call(void *fn, unsigned argc, ...);
#define EFI_COUNT(a,b,c,d,e,f,g,h,i,j,n,...) n
#define EFI_CALL(fn,...) efi_call((void *)(fn), EFI_COUNT(__VA_ARGS__,10,9,8,7,6,5,4,3,2,1), __VA_ARGS__)
