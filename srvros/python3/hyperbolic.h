/* CPython's _math.h provides m_expm1. Use it for small arguments to
 * avoid subtracting nearly equal values. Split the large-argument
 * exponent to keep the intermediate product in range. */
static double srv_sinh(double x)
{
    double a = fabs(x);
    if (a > 20.0) {
        double e = exp(0.5 * a);
        return copysign((0.5 * e) * e, x);
    }
    double t = m_expm1(a);
    return copysign(0.5 * (t + t / (t + 1.0)), x);
}

static double srv_cosh(double x)
{
    double a = fabs(x);
    if (a > 20.0) {
        double e = exp(0.5 * a);
        return (0.5 * e) * e;
    }
    double t = m_expm1(a);
    return 1.0 + (t * t) / (2.0 * (t + 1.0));
}

static double srv_tanh(double x)
{
    double a = fabs(x);
    if (a > 20.0)
        return copysign(1.0, x);
    double t = m_expm1(2.0 * a);
    return copysign(t / (t + 2.0), x);
}
