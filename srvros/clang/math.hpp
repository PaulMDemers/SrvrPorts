// C declarations needed by libc++ 14 inline overloads. Imports remain
// limited to the symbols exported by the Node loader.
extern "C" {
#define UNARY(op) double op(double); float op##f(float); long double op##l(long double);
#define BINARY(op) double op(double,double); float op##f(float,float); long double op##l(long double,long double);
UNARY(cosh) UNARY(sinh) UNARY(tanh) UNARY(acosh) UNARY(asinh) UNARY(atanh)
UNARY(cbrt) UNARY(erf) UNARY(erfc) UNARY(exp2) UNARY(expm1) UNARY(lgamma)
UNARY(log1p) UNARY(logb) UNARY(nearbyint) UNARY(tgamma)
BINARY(fdim) BINARY(fmax) BINARY(fmin) BINARY(hypot) BINARY(nextafter) BINARY(remainder)
#undef UNARY
#undef BINARY
#define DECL(T,N) T modf##N(T,T*); int ilogb##N(T); T nexttoward##N(T,long double); T remquo##N(T,T,int*); T scalbln##N(T,long); T scalbn##N(T,int);
DECL(float,f) DECL(double,) DECL(long double,l)
#undef DECL
}
