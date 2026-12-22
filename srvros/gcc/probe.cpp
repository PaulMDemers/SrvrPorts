extern "C" int puts(const char *);
template<int A> struct Scale { static int times(int b){ return A*b; } };
int main(){if(Scale<6>::times(7)!=42)return 1; puts("CXX_NATIVE_42");return 0;}
