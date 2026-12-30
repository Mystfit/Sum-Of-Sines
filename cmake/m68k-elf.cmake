# The compiler for the console: bare 68000, GCC and binutils for the target m68k-elf.
# It is looked for on the PATH; -DM68K_PREFIX=/some/where/bin/m68k-elf- names another one.
# On Windows, where neither is given, the one that comes with SGDK is used: third_party/SGDK/bin has a GCC 13.2 for Windows.
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR m68k)
set(M68K_PREFIX "m68k-elf-" CACHE STRING "What the names of the cross compiler's programs begin with, with or without a folder")
list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES M68K_PREFIX)

get_filename_component(sgdk_folder ${CMAKE_CURRENT_LIST_DIR}/../third_party/SGDK ABSOLUTE)
if(CMAKE_HOST_WIN32 AND M68K_PREFIX STREQUAL "m68k-elf-")
    find_program(M68K_GCC ${M68K_PREFIX}gcc)
    if(NOT M68K_GCC AND EXISTS ${sgdk_folder}/bin/gcc.exe)
        set(M68K_PREFIX ${sgdk_folder}/bin/ CACHE STRING "" FORCE)
    endif()
endif()
set(M68K_BUNDLED OFF)
if(CMAKE_HOST_WIN32 AND M68K_PREFIX STREQUAL "${sgdk_folder}/bin/")
    set(M68K_BUNDLED ON)
    set(M68K_RANLIB ":")                             # there is none, and ar writes the index anyway. CMake leaves out a ":"
    set(CMAKE_C_FLAGS_INIT   "-B\"${sgdk_folder}/bin\"")  # this gcc only finds its cc1, as and ld when it is told where they are,
    set(CMAKE_ASM_FLAGS_INIT "-B\"${sgdk_folder}/bin\"")
    set(CMAKE_EXE_LINKER_FLAGS_INIT "-L\"${sgdk_folder}/lib\"")    # and its libgcc.a is here
endif()

foreach(tool gcc ar ranlib objcopy objdump)
    string(TOUPPER ${tool} name)
    find_program(M68K_${name} ${M68K_PREFIX}${tool})
    if(NOT M68K_${name})
        message(FATAL_ERROR "${M68K_PREFIX}${tool} was not found. Install m68k-elf-gcc and m68k-elf-binutils (see README.md) "
                            "and put them on the PATH, or give their place with -DM68K_PREFIX=/path/to/bin/m68k-elf-. "
                            "On Windows the ones in third_party/SGDK will do: git submodule update --init")
    endif()
endforeach()

set(CMAKE_C_COMPILER   ${M68K_GCC})
set(CMAKE_ASM_COMPILER ${M68K_GCC})
set(CMAKE_AR           ${M68K_AR} CACHE FILEPATH "")
set(CMAKE_RANLIB       ${M68K_RANLIB} CACHE FILEPATH "")
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)    # there is no system to link a test program for
