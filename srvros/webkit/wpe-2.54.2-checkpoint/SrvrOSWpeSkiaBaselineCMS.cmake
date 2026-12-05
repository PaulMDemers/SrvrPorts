# Private provider hook for the WPE 2.54.2 diagnostic Skia target.
if (NOT TARGET Skia OR NOT WTF_OS_SRVROS OR NOT (PORT STREQUAL "WPE")
    OR NOT SRVROS_WPE_STATIC_DIAGNOSTIC)
    message(FATAL_ERROR "SrvrOSWpeSkia.cmake requires the SrvrOS WPE static diagnostic Skia target")
endif ()

function(srvros_configure_wpe_skia)
    get_filename_component(build_root "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/.." ABSOLUTE)
    set(math "${build_root}/skia-raster-probe/math-bridge")
    set(locale "${build_root}/skia-locale-port")
    set(header "${math}/skia-c-math/include/probe-math.h")
    set(float_math "${math}/skia-c-math/target/libskia-probe-math-c-math.a")
    set(double_math "${math}/skia-double-math/run-9i5nccwt/libskia-probe-double-math.a")
    set(charconv "${locale}/libskia-charconv.a")


    set(ilogbf_header "${math}/ilogbf/probe-ilogbf.h")
    set(ilogbf_archive "${math}/ilogbf/run-y3uye25f/libskia-probe-ilogbf.a")
    set(pinned_inputs
        "${ilogbf_header}|b2f9bf3256b1b3527bd54493261293f787b1a1560281a8c996f137881c94f9e2"
        "${ilogbf_archive}|7c77b2b512fd35c3d32ae25447a63074151058e0ddf934e7c6b0fbb1c190a3ce"
        "${header}|abac17faf50b94d63db506a331e7566ac3d19abd826ae98cdd86e669f630eed5"
        "${math}/copysignf/include/probe-math.h|32dcfc862a1722a09e65cd266ecc3a76d383c576b94463f8d99865fa32028022"
        "${math}/llroundf/include/probe-math.h|ddead9a4e38dfaba7b69d2426cee346817adfb9c0c31600516dbaef59532b90f"
        "${math}/include/probe-math.h|49fd0cfe964ccfba8598268c5c4da595a59f02f85c43043a5b4eaf43cb388c3a"
        "${float_math}|8ce56ae31fe3f2a94ed6217c19768fd2e05c914c8ee010b01157d24ef07ce5a9"
        "${double_math}|5482737e20adf173999715ba1f9b8f0b24ae8575aa8f4ebf2f449363826b65f7"
        "${charconv}|def560bd09386a5f4ba478abdfb8e4fa6f48110faef42ab4be208a3cb0ce3c80"
    )
    foreach(entry IN LISTS pinned_inputs)
        string(REPLACE "|" ";" fields "${entry}")
        list(GET fields 0 path)
        list(GET fields 1 expected)
        file(SHA256 "${path}" actual)
        if (NOT actual STREQUAL expected)
            message(FATAL_ERROR "Pinned SrvrOS Skia provider changed: ${path}")
        endif ()
    endforeach ()

    # SrvrOS uses the POSIX semaphore and host support paths.
    target_compile_definitions(Skia PUBLIC SK_BUILD_FOR_UNIX)
    target_compile_options(Skia PRIVATE
        "$<$<COMPILE_LANGUAGE:CXX>:SHELL:-include \"${header}\">"
    )
    set_property(SOURCE
        modules/skcms/skcms.cc
        modules/skcms/src/skcms_TransformBaseline.cc
        modules/skcms/src/skcms_TransformHsw.cc
        modules/skcms/src/skcms_TransformSkx.cc
        APPEND PROPERTY COMPILE_DEFINITIONS SKCMS_DISABLE_HSW SKCMS_DISABLE_SKX)
    set_property(SOURCE src/gpu/ganesh/geometry/GrTriangulator.cpp APPEND
        PROPERTY COMPILE_OPTIONS "-include" "${ilogbf_header}")
    target_link_libraries(Skia PRIVATE "${float_math}" "${double_math}" "${charconv}" "${ilogbf_archive}")
endfunction()

srvros_configure_wpe_skia()
