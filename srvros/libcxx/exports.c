// The executable owns the Itanium ABI state and unwinder. Bind DSOs to the
// same definitions, including typeinfo used to match standard exceptions.
// Take addresses through aliases so C does not declare C++ calling conventions.
#include <string.h>

#define EXPORT(name) do { \
    extern const char symbol_##name[] __asm__(#name); \
    if (!strcmp(symbol, #name)) return (void *)symbol_##name; \
} while (0)

void *__srvros_cxx_export(const char *symbol) {
    EXPORT(__gxx_personality_v0);
    EXPORT(_Unwind_Resume);
    EXPORT(_Unwind_Backtrace);
    EXPORT(_Unwind_FindEnclosingFunction);
    EXPORT(_Unwind_GetCFA);
    EXPORT(_Unwind_GetDataRelBase);
    EXPORT(_Unwind_GetIP);
    EXPORT(_Unwind_GetIPInfo);
    EXPORT(_Unwind_GetLanguageSpecificData);
    EXPORT(_Unwind_GetRegionStart);
    EXPORT(_Unwind_GetTextRelBase);
    EXPORT(_Unwind_SetGR);
    EXPORT(_Unwind_SetIP);
    EXPORT(__cxa_allocate_exception);
    EXPORT(__cxa_free_exception);
    EXPORT(__cxa_throw);
    EXPORT(__cxa_rethrow);
    EXPORT(__cxa_begin_catch);
    EXPORT(__cxa_end_catch);
    EXPORT(__cxa_get_exception_ptr);
    EXPORT(__cxa_call_terminate);
    EXPORT(__cxa_bad_cast);
    EXPORT(__cxa_bad_typeid);
    EXPORT(__cxa_throw_bad_array_new_length);
    EXPORT(__cxa_guard_acquire);
    EXPORT(__cxa_guard_abort);
    EXPORT(__cxa_guard_release);
    EXPORT(__cxa_pure_virtual);
    EXPORT(__dynamic_cast);
    EXPORT(_Znwm);
    EXPORT(_Znam);
    EXPORT(_ZdlPv);
    EXPORT(_ZdaPv);
    EXPORT(_ZdlPvm);
    EXPORT(_ZdaPvm);
    EXPORT(_ZSt9terminatev);
    EXPORT(_ZSt19uncaught_exceptionsv);
    EXPORT(_ZSt17current_exceptionv);
    EXPORT(_ZSt17rethrow_exceptionSt13exception_ptr);
    EXPORT(_ZNSt13exception_ptrC1ERKS_);
    EXPORT(_ZNSt13exception_ptrD1Ev);
    EXPORT(_ZNSt13exception_ptraSERKS_);
    EXPORT(_ZTVN10__cxxabiv117__class_type_infoE);
    EXPORT(_ZTVN10__cxxabiv120__si_class_type_infoE);
    EXPORT(_ZTVN10__cxxabiv121__vmi_class_type_infoE);
    EXPORT(_ZTIi);
    EXPORT(_ZTIl);
    EXPORT(_ZTId);
    EXPORT(_ZTIPKc);
    EXPORT(_ZTISt9exception);
    EXPORT(_ZTISt9bad_alloc);
    EXPORT(_ZTISt8bad_cast);
    EXPORT(_ZTVSt9exception);
    EXPORT(_ZNSt9exceptionD1Ev);
    EXPORT(_ZNSt9exceptionD2Ev);
    EXPORT(_ZNSt13runtime_errorC1EPKc);
    EXPORT(_ZNSt13runtime_errorC2EPKc);
    EXPORT(_ZNSt11logic_errorC1EPKc);
    EXPORT(_ZNSt11logic_errorC2EPKc);
    EXPORT(_ZNKSt13runtime_error4whatEv);
    EXPORT(_ZNKSt11logic_error4whatEv);
#define STANDARD_ERROR(type) \
    EXPORT(_ZTISt##type); EXPORT(_ZTVSt##type); \
    EXPORT(_ZNSt##type##D1Ev); EXPORT(_ZNSt##type##D2Ev)
    STANDARD_ERROR(13runtime_error);
    STANDARD_ERROR(11logic_error);
    STANDARD_ERROR(11range_error);
    STANDARD_ERROR(12domain_error);
    STANDARD_ERROR(12length_error);
    STANDARD_ERROR(12out_of_range);
    STANDARD_ERROR(14overflow_error);
    STANDARD_ERROR(15underflow_error);
    STANDARD_ERROR(16invalid_argument);
    return NULL;
}
