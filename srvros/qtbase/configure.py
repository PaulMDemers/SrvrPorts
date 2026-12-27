#!/usr/bin/env python3
"""Cross-build Qt Base for SrvrOS or run the smaller Widgets compiler probe."""
import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile

PORT = Path(__file__).resolve().parent
sys.path.insert(0, str(PORT.parent / 'wayland'))
from build import CC, ROOT, ZIG, archives, run

OUT = ROOT / 'build/qt'
WAYLAND = ROOT / 'build/wayland'
SOURCE = 'qtbase-everywhere-src-6.10.2'
SOURCES = {
    SOURCE: ('https://archive.ubuntu.com/ubuntu/pool/universe/q/qt6-base/qt6-base_6.10.2+dfsg.orig.tar.xz',
             'b5f8b150b1f0dd8a3ec51764cfd7817562f6b543b5f37dc5cab7c7f1823d313d')
}


def prepare(archive, directory, native):
    source = directory / SOURCE
    with tarfile.open(archive) as tar:
        tar.extractall(directory, filter='data')
    run('patch', '--batch', '-p1', '-F0', '-i', PORT / 'srvros.patch', cwd=source)
    if native:
        for name in ('native.patch', 'xkb.patch', 'editor.patch', 'drag.patch', 'shm.patch', 'dialog.patch'):
            run('patch', '--batch', '-p1', '-F0', '-i', PORT / name, cwd=source)
        shutil.copyfile(PORT / 'qsrvrosfiledialog_p.h', source / 'src/widgets/dialogs/qsrvrosfiledialog_p.h')
    spec = source / 'mkspecs/srvros-clang'
    spec.mkdir(exist_ok=True)
    shutil.copyfile(PORT / 'qplatformdefs.h', spec / 'qplatformdefs.h')
    for tool in ('ar', 'ranlib'):
        path = directory / tool
        path.write_text(f'#!/bin/sh\nexec {shlex.quote(str(ZIG))} {tool} "$@"\n')
        path.chmod(0o755)
    # CMake clears UNIX during Generic platform initialization. Restore it
    # after project() so Qt includes its Unix dispatcher, files and threads.
    platform = directory / 'platform.cmake'
    platform.write_text('set(UNIX TRUE)\n')
    toolchain = directory / 'toolchain.cmake'
    toolchain.write_text(f'''set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_PROJECT_INCLUDE "{platform}")
set(CMAKE_C_COMPILER "{CC}")
set(CMAKE_CXX_COMPILER "{PORT / 'cxx'}")
set(CMAKE_AR "{directory / 'ar'}")
set(CMAKE_RANLIB "{directory / 'ranlib'}")
set(CMAKE_FIND_ROOT_PATH "{ROOT / 'build/sysroot/srvros'}")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
''')
    return source, toolchain


def compile_probe(target, environment, media):
    def compile_object(obj):
        command = subprocess.check_output(['ninja', '-t', 'commands', '-s', obj],
                                          cwd=target, env=environment, text=True)
        print(f'Compiling {obj}', flush=True)
        run(*shlex.split(command), cwd=target, env=environment)

    # Use the generated per-file commands. A normal Ninja object target
    # pulls in complete QtCore and QtGui archives via autogen ordering.
    run('ninja', '-C', target, '-j2', 'Core_sync_headers', 'Gui_sync_headers',
        'Widgets_sync_headers', 'WaylandGlobalPrivate_sync_headers',
        'WaylandClient_sync_headers', env=environment)
    if media:
        run('ninja', '-C', target, '-j2', 'PngPrivate_sync_headers', 'ZlibPrivate_sync_headers', env=environment)
        compile_object('src/3rdparty/libpng/CMakeFiles/BundledLibpng.dir/png.c.obj')
        units = (
            ('gui', 'Gui', ('image/qpnghandler',)),
            ('widgets', 'Widgets', ('itemviews/qlistwidget', 'itemviews/qtreewidget', 'itemviews/qtablewidget')),
        )
    else:
        units = (
            ('gui', 'Gui', ('kernel/qdrag', 'kernel/qsimpledrag', 'kernel/qdnd')),
            ('widgets', 'Widgets', ('widgets/qwidgettextcontrol', 'widgets/qplaintextedit')),
            ('plugins/platforms/wayland', 'WaylandClient',
             ('qwaylanddnd', 'qwaylandintegration', 'qwaylanddatadevice', 'qwaylanddataoffer', 'qwaylanddatasource')),
        )
    for path, module, sources in units:
        directory = target / 'src' / path
        info = directory / 'CMakeFiles' / f'{module}_autogen.dir/AutogenInfo.json'
        if module == 'WaylandClient':
            # The scanner's C++ sources are inputs to AUTOMOC, but their
            # regular Ninja targets also order the complete GUI library.
            generated = [h.with_suffix('.cpp') for h in directory.glob('qwayland-*.h')]
            generated += [directory / (h.stem[1:] + '-protocol.c') for h in generated]
            for output in generated:
                command = subprocess.check_output(
                    ['ninja', '-t', 'commands', '-s', output.relative_to(target)],
                    cwd=target, env=environment, text=True)
                args = shlex.split(command)
                if args[:3] != ['cd', str(directory), '&&'] or args[-2:] != ['>', str(output)]:
                    raise RuntimeError(f'Unexpected Qt scanner command for {output}')
                with output.open('wb') as stream:
                    if args[-4] == '<':
                        with open(args[-3], 'rb') as src:
                            run(*args[3:-4], cwd=directory, env=environment, stdin=src, stdout=stream)
                    else:
                        run(*args[3:-2], cwd=directory, env=environment, stdout=stream)
        run('cmake', '-E', 'cmake_autogen', info, 'MinSizeRel', cwd=directory, env=environment)
        for source in sources:
            compile_object(f'src/{path}/CMakeFiles/{module}.dir/{source}.cpp.obj')

    targets = subprocess.check_output(['ninja', '-t', 'targets', 'all'], cwd=target,
                                      env=environment, text=True)
    editor, = [line.split(':', 1)[0] for line in targets.splitlines()
               if 'srvros_editor.dir/' in line and '/editor.cpp.obj:' in line]
    compile_object(editor)


def configure(prefix, scanner, archive, build):
    lib = prefix / 'lib/x86_64-linux-gnu'
    environment = dict(os.environ, LD_LIBRARY_PATH=str(lib), PKG_CONFIG_LIBDIR=os.devnull,
                       PKG_CONFIG_PATH='')
    native = build != 'probe'
    probe = build in ('drag-probe', 'media-probe')
    media = build in ('media-probe', 'media')
    directory = OUT / (build if probe else 'native' if native else 'cross')
    directory.mkdir(exist_ok=True)
    source, toolchain = prepare(archive, directory, native)
    target = directory / 'target'
    disabled = ('cursor', 'wayland_server', 'opengl', 'vulkan', 'dbus', 'icu', 'xcb',
                'glib', 'network', 'sql', 'xml', 'printsupport')
    enabled = ('gui', 'widgets', 'qtwaylandscanner', 'waylandscanner', 'wayland',
               'wayland_client', 'wayland_client_xdg_shell')
    options = []
    if native:
        # Static raster client with the Unix event loop and xdg-shell.
        enabled += (
            'poll_ppoll', 'freetype', 'harfbuzz', 'xkbcommon', 'clipboard', 'wayland_datadevice',
            'menu', 'menubar', 'textedit', 'inputdialog', 'messagebox', 'filedialog', 'wheelevent', 'draganddrop',
        )
        disabled += (
            'stack_protector', 'backtrace', 'process', 'inotify', 'library', 'timezone',
            'filesystemwatcher', 'concurrent', 'testlib', 'gtk3', 'systemtrayicon',
            'graphicsview', 'wayland_client_wl_shell', 'wayland_client_fullscreen_shell_v1',
            'wayland_client_primary_selection', 'sessionmanager',
            'whatsthis', 'imageformatplugin', 'jpeg', 'gif', 'png', 'pdf',
            'textmarkdownreader', 'textmarkdownwriter', 'textodfwriter', 'accessibility',
            'qtgui_threadpool', 'vnc', 'directfb', 'linuxfb',
            'openssl', 'evdev', 'fontdialog', 'colordialog', 'scroller', 'mdiarea',
            'wizard', 'calendarwidget', 'dockwidget', 'splashscreen', 'toolbox',
            'lcdnumber', 'graphicseffect', 'undoview', 'tablewidget', 'treewidget',
            'listwidget', 'dial', 'syntaxhighlighter', 'datetimeedit', 'datawidgetmapper',
            'columnview',
        )
        options = [
            f'-DSRVROS_ROOT={ROOT}', '-DQT_UNITY_BUILD=' + ('OFF' if probe else 'ON'),
            '-DQT_UNITY_BUILD_BATCH_SIZE=10',
            f'-DXKB_INCLUDE_DIR={WAYLAND}/include',
            f'-DXKB_LIBRARY={WAYLAND}/lib/libxkbcommon.a',
        ]
        if media:
            extra = ('png', 'listwidget', 'treewidget', 'tablewidget')
            disabled = tuple(feature for feature in disabled if feature not in extra)
            enabled += extra
            options.append('-DINPUT_libpng=qt')
    # FindThreads tests pthread_cancel, absent from the SDK. The supported
    # pthread operations are part of libsrvros rather than a separate library.
    run('cmake', '--fresh', '-S', source, '-B', target, '-G', 'Ninja', '--toolchain', toolchain,
        f'-DQT_HOST_PATH={prefix}', f'-DQT_HOST_PATH_CMAKE_DIR={lib}/cmake',
        '-DQT_QMAKE_TARGET_MKSPEC=srvros-clang', '-DCMAKE_HAVE_LIBC_PTHREAD=1',
        # The C SDK's assert.h does not provide the C11 macro used by Qt.
        '-DCMAKE_C_FLAGS=-Dstatic_assert=_Static_assert',
        '-DCMAKE_BUILD_TYPE=MinSizeRel', '-DBUILD_SHARED_LIBS=OFF', '-DQT_BUILD_EXAMPLES=OFF',
        '-DQT_BUILD_TESTS=OFF', '-DQT_BUILD_BENCHMARKS=OFF', '-DINPUT_opengl=no',
        '-DQT_BUILD_TOOLS_WHEN_CROSSCOMPILING=OFF', '-DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON',
        f'-DWaylandScanner_EXECUTABLE={scanner}', f'-DWayland_Client_INCLUDE_DIR={WAYLAND}/include',
        f'-DWayland_VERSION_HEADER={WAYLAND}/include/wayland-version.h',
        f'-DWayland_Client_LIBRARY={WAYLAND}/lib/libwayland-client.a',
        f'-DCMAKE_INSTALL_PREFIX={directory}/prefix', '-DQT_FEATURE_reduce_relocations=OFF',
        *options, *(f'-DFEATURE_{feature}=OFF' for feature in disabled),
        *(f'-DFEATURE_{feature}=ON' for feature in enabled), env=environment)
    cache = (target / 'CMakeCache.txt').read_text().splitlines()
    for feature in enabled:
        if f'QT_FEATURE_{feature}:INTERNAL=ON' not in cache:
            raise RuntimeError(f'Qt disabled required feature {feature}')
    if probe:
        compile_probe(target, environment, media)
        return
    if native:
        targets = ['srvros_qtcore']
        if build in ('widgets', 'media'):
            targets.extend(('srvros_hello', 'srvros_editor', 'srvros_calculator', 'srvros_clipboard'))
        if build == 'media':
            targets.append('srvros_viewer')
        # The full archive build takes longer than the individual probe timeout.
        subprocess.run(['ninja', '-C', target, '-j2', *targets], check=True, env=environment)
        return
    run('ninja', '-C', target, '-j2', 'Core_sync_headers', 'Gui_sync_headers',
        'Widgets_sync_headers', 'WaylandClient_sync_headers', env=environment)
    include = target / 'include'
    obj = directory / 'hello-srvros.o'
    run(PORT / 'cxx', f'-I{include}', *(f'-I{include}/Qt{m}' for m in ('Core', 'Gui', 'Widgets')),
        f'-I{source}/mkspecs/srvros-clang', '-DQT_STATIC', '-DQT_NO_DEBUG', '-Os',
        '-c', ROOT / 'userspace/qt/hello.cpp', '-o', obj)
    # Compile one real QtCore unit, including moc, PCRE2 and zlib, without
    # claiming a library link. This also catches missing platform headers.
    run('ninja', '-C', target, '-j2',
        'src/corelib/CMakeFiles/Core.dir/kernel/qcoreapplication.cpp.obj', env=environment)
    print(f'SrvrOS compile-only probe passed. Unlinked application object in {obj}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='download missing pinned sources')
    parser.add_argument('--qt-prefix', type=Path, default=Path('/usr'))
    parser.add_argument('--build', choices=('probe', 'core', 'widgets', 'drag-probe', 'media', 'media-probe'), default='probe',
                        help='compile the sample object or build native static libraries')
    parser.add_argument('--scanner', default='wayland-scanner')
    args = parser.parse_args()
    scanner = shutil.which(args.scanner)
    if not scanner:
        parser.error('install wayland-scanner or specify --scanner PATH')
    required = [ROOT / 'build/sysroot/srvros/cxx-link.rsp', WAYLAND / 'lib/libwayland-client.a']
    if args.build != 'probe':
        required += [WAYLAND / 'lib/libxkbcommon.a', WAYLAND / 'include/xkbcommon/xkbcommon.h']
    for path in required:
        if not path.is_file():
            parser.error(f'build prerequisite missing: {path}')
    sources = archives(args.fetch, SOURCES, OUT / 'archives')
    configure(args.qt_prefix.resolve(), Path(scanner).resolve(), sources[SOURCE], args.build)


if __name__ == '__main__':
    main()
