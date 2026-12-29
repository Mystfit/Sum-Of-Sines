/* made by tools/art, do not edit */
        .section .rodata.tables,"a"
        .balign 2
        .globl sine
sine:
        .incbin "gen/tables.bin",0,320
        .balign 2
        .globl wave_tab
wave_tab:
        .incbin "gen/tables.bin",320,10240
        .balign 2
        .globl polar
polar:
        .incbin "gen/tables.bin",10560,32768
        .balign 2
