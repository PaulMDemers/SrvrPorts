# Included after the Qt Base targets are defined by the pinned source tree.
add_executable(srvros_qtcore "${SRVROS_ROOT}/tools/test_qt_core.cpp")
target_link_libraries(srvros_qtcore PRIVATE Qt6::Core)

set(apps hello editor calculator clipboard)
if(QT_FEATURE_imageformat_png AND QT_FEATURE_listwidget)
    list(APPEND apps viewer)
endif()
set(clients srvros_qtcore)
foreach(app IN LISTS apps)
    list(APPEND clients srvros_${app})
    if(app STREQUAL "clipboard")
        set(client "${SRVROS_ROOT}/tools/test_clipboard_qt.cpp")
    else()
        set(client "${SRVROS_ROOT}/userspace/qt/${app}.cpp")
    endif()
    qt6_add_executable(srvros_${app} MANUAL_FINALIZATION "${client}")
    if(app STREQUAL "calculator")
        set(example "${CMAKE_SOURCE_DIR}/examples/widgets/widgets/calculator")
        target_sources(srvros_calculator PRIVATE
            "${example}/button.cpp" "${example}/button.h"
            "${example}/calculator.cpp" "${example}/calculator.h")
        target_include_directories(srvros_calculator PRIVATE "${example}")
        set_target_properties(srvros_calculator PROPERTIES AUTOMOC ON)
    endif()
    target_compile_definitions(srvros_${app} PRIVATE SRVROS_QT_COMPOSE)
    target_link_libraries(srvros_${app} PRIVATE Qt6::Widgets Qt6::QComposePlatformInputContextPlugin
        Qt6::QWaylandIntegrationPlugin Qt6::QWaylandXdgShellIntegrationPlugin
        "${SRVROS_ROOT}/build/wayland/lib/libffi.a")
    qt6_import_plugins(srvros_${app} NO_DEFAULT)
    qt6_finalize_target(srvros_${app})
endforeach()

set_target_properties(${clients} PROPERTIES
    SUFFIX ".elf"
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
