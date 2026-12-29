        .section .rodata.song
        .globl  song_data, player_data, player_end
        .balign 32768
song_data:
        .incbin "gen/song.bin"
        .balign 2
player_data:
        .incbin "gen/player.bin"
player_end:
        .balign 2
