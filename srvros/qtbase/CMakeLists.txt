# Included after the Qt Base targets are defined by the pinned source tree.
add_executable(srvros_qtcore "${SRVROS_ROOT}/tools/test_qt_core.cpp")
target_link_libraries(srvros_qtcore PRIVATE Qt6::Core)

foreach(app IN ITEMS hello editor)
    qt6_add_executable(srvros_${app} MANUAL_FINALIZATION "${SRVROS_ROOT}/userspace/qt/${app}.cpp")
    target_link_libraries(srvros_${app} PRIVATE Qt6::Widgets
        Qt6::QWaylandIntegrationPlugin Qt6::QWaylandXdgShellIntegrationPlugin
        "${SRVROS_ROOT}/build/wayland/lib/libffi.a")
    qt6_import_plugins(srvros_${app} NO_DEFAULT)
    qt6_finalize_target(srvros_${app})
endforeach()

set_target_properties(srvros_qtcore srvros_hello srvros_editor PROPERTIES
    SUFFIX ".elf"
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
