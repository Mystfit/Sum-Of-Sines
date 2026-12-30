# Builds SGDK's library (target "md") out of the submodule, without writing anything into it.
#
# The library that comes with SGDK is not used, and neither is SGDK's own CMakeLists.txt: that one builds inside its source folder
# and doesn't know about NO_LATE_COMBINE (see ../CMakeLists.txt). The flags are those of SGDK's makelib.gen, release.
set(SGDK ${PROJECT_SOURCE_DIR}/third_party/SGDK)
set(SGDK_OUT ${PROJECT_BINARY_DIR}/sgdk)
if(NOT EXISTS ${SGDK}/md.ld)
    message(FATAL_ERROR "third_party/SGDK is empty. Get it with: git submodule update --init")
endif()

find_program(JAVA java HINTS ENV JAVA_HOME PATH_SUFFIXES bin NO_DEFAULT_PATH)
if(CMAKE_HOST_WIN32)      # MSYS2's shells don't take over the PATH of Windows
    file(GLOB java_folders "$ENV{ProgramW6432}/Eclipse Adoptium/*/bin" "$ENV{ProgramW6432}/Java/*/bin" "$ENV{ProgramW6432}/Microsoft/jdk-*/bin")
endif()
find_program(JAVA java HINTS ${java_folders} /home/linuxbrew/.linuxbrew/opt/openjdk/bin /opt/homebrew/opt/openjdk/bin /usr/local/opt/openjdk/bin)
if(JAVA)      # on a Mac without Java, /usr/bin/java is there but only says where to get one
    execute_process(COMMAND ${JAVA} -version RESULT_VARIABLE java_result OUTPUT_QUIET ERROR_QUIET)
endif()
if(NOT JAVA OR NOT java_result EQUAL 0)
    unset(JAVA CACHE)
    message(FATAL_ERROR "No working java was found: SGDK's resource compiler needs version 8 or later (see README.md)")
endif()

# sjasm and bintos: SGDK's own together with its compiler, otherwise built by the computer's compiler
if(M68K_BUNDLED)
    set(SJASM  ${SGDK}/bin/sjasm.exe)
    set(BINTOS ${SGDK}/bin/bintos.exe)
    add_custom_target(host_tools)
else()
    include(ExternalProject)
    set(host_bin ${PROJECT_BINARY_DIR}/host-tools)
    set(SJASM  ${host_bin}/sjasm${CMAKE_HOST_EXECUTABLE_SUFFIX})
    set(BINTOS ${host_bin}/bintos${CMAKE_HOST_EXECUTABLE_SUFFIX})
    ExternalProject_Add(host_tools
        SOURCE_DIR ${PROJECT_SOURCE_DIR}/cmake/host-tools
        BINARY_DIR ${host_bin}
        CMAKE_ARGS -DSGDK=${SGDK} -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=${host_bin}
        INSTALL_COMMAND ""
        BUILD_BYPRODUCTS ${SJASM} ${BINTOS})
endif()

foreach(kind c s s80)                # folder by folder from the top, like makelib.gen: the order decides where things end up in the ROM
    file(GLOB sgdk_${kind} CONFIGURE_DEPENDS ${SGDK}/src/*.${kind})
    foreach(depth "*" "*/*")
        file(GLOB more CONFIGURE_DEPENDS ${SGDK}/src/${depth}/*.${kind})
        list(APPEND sgdk_${kind} ${more})
    endforeach()
endforeach()
list(REMOVE_ITEM sgdk_c ${SGDK}/src/boot/rom_header.c)   # the game brings these two
list(REMOVE_ITEM sgdk_s ${SGDK}/src/boot/sega.s)

# Z80 drivers: .s80 -> binary -> .s and .h
set(generated)
foreach(source ${sgdk_s80})
    file(RELATIVE_PATH name ${SGDK} ${source})
    string(REGEX REPLACE "[.]s80$" "" name ${name})
    get_filename_component(folder ${SGDK_OUT}/${name} DIRECTORY)
    file(MAKE_DIRECTORY ${folder})
    add_custom_command(OUTPUT ${SGDK_OUT}/${name}.s ${SGDK_OUT}/${name}.h
        COMMAND ${SJASM} -q -isrc -iinc -iinc/snd ${name}.s80 ${SGDK_OUT}/${name}.o80 ${SGDK_OUT}/${name}.lst
        COMMAND ${BINTOS} ${SGDK_OUT}/${name}.o80 ${SGDK_OUT}/${name}.s
        DEPENDS ${source} host_tools ${SJASM} ${BINTOS}
        WORKING_DIRECTORY ${SGDK} COMMENT "Assembling ${name}.s80" VERBATIM)
    list(APPEND generated ${SGDK_OUT}/${name}.s)
endforeach()

# The font and the logo
file(MAKE_DIRECTORY ${SGDK_OUT}/res)
file(GLOB_RECURSE sgdk_res CONFIGURE_DEPENDS ${SGDK}/res/image/* ${SGDK}/res/sound/*)
add_custom_command(OUTPUT ${SGDK_OUT}/res/libres.s ${SGDK_OUT}/res/libres.h
    COMMAND ${JAVA} -jar ${SGDK}/bin/rescomp.jar res/libres.res ${SGDK_OUT}/res/libres.s
    DEPENDS ${SGDK}/res/libres.res ${sgdk_res}
    WORKING_DIRECTORY ${SGDK} COMMENT "Converting SGDK's resources" VERBATIM)

add_library(md STATIC ${SGDK_OUT}/res/libres.s ${SGDK_OUT}/res/libres.h ${generated} ${sgdk_s} ${sgdk_c})
target_include_directories(md PRIVATE ${SGDK}/inc ${SGDK_OUT})
target_compile_options(md PRIVATE -DSGDK_GCC -m68000 -w -fno-builtin -fms-extensions -ffunction-sections -fdata-sections
    -O3 -fuse-linker-plugin -fno-web -fno-gcse -fno-tree-loop-ivcanon -fomit-frame-pointer -flto=auto -ffat-lto-objects ${NO_LATE_COMBINE}
    $<$<COMPILE_LANGUAGE:ASM>:-xassembler-with-cpp> $<$<COMPILE_LANGUAGE:ASM>:-Wa,--register-prefix-optional,--bitwise-or>)
