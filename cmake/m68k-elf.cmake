# The compiler for the console: bare 68000, GCC and binutils for the target m68k-elf.
# It is looked for on the PATH; -DM68K_PREFIX=/some/where/bin/m68k-elf- names another one.
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR m68k)
set(M68K_PREFIX "m68k-elf-" CACHE STRING "What the names of the cross compiler's programs begin with, with or without a folder")
list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES M68K_PREFIX)

foreach(tool gcc ar ranlib objcopy objdump)
    string(TOUPPER ${tool} name)
    find_program(M68K_${name} ${M68K_PREFIX}${tool})
    if(NOT M68K_${name})
        message(FATAL_ERROR "${M68K_PREFIX}${tool} was not found. Install m68k-elf-gcc and m68k-elf-binutils (see README.md) "
                            "and put them on the PATH, or give their place with -DM68K_PREFIX=/path/to/bin/m68k-elf-")
    endif()
endforeach()

set(CMAKE_C_COMPILER   ${M68K_GCC})
set(CMAKE_ASM_COMPILER ${M68K_GCC})
set(CMAKE_AR           ${M68K_AR} CACHE FILEPATH "")
set(CMAKE_RANLIB       ${M68K_RANLIB} CACHE FILEPATH "")
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)    # there is no system to link a test program for
