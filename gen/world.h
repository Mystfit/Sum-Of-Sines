/* made by tools/art, do not edit */
#pragma once
#include <genesis.h>
extern const u32 halo6[];
extern const u32 halo8[];
extern const u32 halo9[];
extern const u32 halo10[];
extern const u32 halo11[];
extern const u32 halo12[];
extern const u32 sea_tiles[];
extern const u16 sea_far[];
extern const u16 sea_near[];
extern const u16 sea_pal[];
extern const u32 hills_tiles[];
extern const u16 hills_far[];
extern const u16 hills_near[];
extern const u16 hills_pal[];
extern const u32 houses_tiles[];
extern const u16 houses_far[];
extern const u16 houses_near[];
extern const u16 houses_pal[];
extern const u32 clouds_tiles[];
extern const u16 clouds_far[];
extern const u16 clouds_near[];
extern const u16 clouds_pal[];
extern const u32 sprite_tiles[];
extern const u32 snow_tiles[];
extern const u32 card0_tiles[];
extern const u16 card0_map[];
extern const u32 card1_tiles[];
extern const u16 card1_map[];
extern const u32 card2_tiles[];
extern const u16 card2_map[];
extern const u32 card3_tiles[];
extern const u16 card3_map[];
extern const u32 card4_tiles[];
extern const u16 card4_map[];
extern const u32 card5_tiles[];
extern const u16 card5_map[];
extern const u32 card6_tiles[];
extern const u16 card6_map[];
extern const u32 title_tiles[];
extern const u16 title_map[];
#define HALO_TABLE {halo6,halo8,halo9,halo10,halo11,halo12}
#define SEA_N 994
#define HILLS_N 1085
#define HOUSES_N 818
#define CLOUDS_N 669
#define SPR_DOT 0
#define SPR_DUST 1
#define SPR_PEN 2
#define SPR_LED 6
#define SPR_STAR0 7
#define SPR_STAR1 11
#define SPR_STAR2 15
#define SPR_STAR3 19
#define SPR_ARC 23
#define SPRITE_N 39
#define CARD0_N 94
#define CARD1_N 71
#define CARD2_N 67
#define CARD3_N 260
#define CARD4_N 182
#define CARD5_N 106
#define CARD6_N 89
#define CARDS 7
#define CARD_TABLE {{card0_tiles,card0_map,CARD0_N},{card1_tiles,card1_map,CARD1_N},{card2_tiles,card2_map,CARD2_N},{card3_tiles,card3_map,CARD3_N},{card4_tiles,card4_map,CARD4_N},{card5_tiles,card5_map,CARD5_N},{card6_tiles,card6_map,CARD6_N}}
#define TITLE_N 84
