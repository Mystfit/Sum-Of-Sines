// Sum of Sines, the film. One function per scene, in the order in which they are seen. The times are those of the score.
#include "film.h"
static const Room zooms[ZOOMS] = ZOOM_TABLE, door = { door_tiles, door_map }, sit = { sit_tiles, sit_map };
static const Pose full[FULL_POSES] = FULL_TABLE, few[FEW_POSES] = FEW_TABLE, rises[RISES] = RISE_TABLE;
static const u32* const halos[6] = HALO_TABLE; static const Card cards[CARDS] = CARD_TABLE;
static u16 frames;                                      // pictures shown in this scene
static u8 old[4][160];
static inline s16 CLAMP(s16 x, s16 a, s16 b) { return x < a ? a : x > b ? b : x; }
#define NEXT() (frame(), frames++)

// ---- colours -------------------------------------------------------------------------------------------------------------------
u16 scale(u16 c, u16 u) { u16 r = c >> 1 & 7, g = c >> 5 & 7, b = c >> 9 & 7; return ((b * u + 8) >> 4) << 9 | ((g * u + 8) >> 4) << 5 | ((r * u + 8) >> 4) << 1; }
u16 blend(u16 a, u16 b, u16 u)
{
    u16 v = 16 - u; return (((a >> 9 & 7) * v + (b >> 9 & 7) * u + 8) >> 4) << 9 | (((a >> 5 & 7) * v + (b >> 5 & 7) * u + 8) >> 4) << 5 | (((a >> 1 & 7) * v + (b >> 1 & 7) * u + 8) >> 4) << 1;
}
void set_pal(u16 line, const u16* w, u16 n) { u16* c = cram + line * 16; while (n--) *c++ = *w++; }
void mix_pal(u16 first, u16 n, u16 a, u16 b, u16 u) { for (u16 i = 0; i < n; i++) cram[first + i] = scale(blend(a, b, n > 1 ? i * 16 / (n - 1) : 16), u); }
void black(u16 n) { fade = 0; while (n--) frame(); }
static void clean(void)                                 // an empty stage
{
    fade = 0; hscroll_all(0, 0); memset(vscroll, 0, sizeof vscroll); frame();
    fill_map(V_PLANE_A, 0, 32, 0); fill_map(V_PLANE_B, 0, 32, 0); memset(cram, 0, sizeof cram); hscroll_all(0, 0); frames = 0;
}
static void sprite_colours(u16 pal)
{
    static const u16 c[12] = { RGB(1, 1, 3), RGB(3, 4, 6), RGB(7, 7, 7), RGB(0, 2, 4), RGB(1, 5, 6), RGB(4, 7, 7), RGB(3, 0, 0), RGB(7, 1, 1), RGB(1, 1, 3), RGB(2, 3, 6), RGB(5, 6, 7), RGB(7, 7, 7) };
    set_pal(0, c, 0); for (u16 i = 0; i < 12; i++) cram[pal * 16 + 1 + i] = c[i];
}

// ---- stars: a glint of the PSG is always a star -------------------------------------------------------------------------------------
static struct { s16 x, y; u16 age; } star[8]; static u16 glint, star_next; static s16 sx0, sx1, sy0, sy1;
static void sky_is(s16 x0, s16 y0, s16 x1, s16 y1) { sx0 = x0; sx1 = x1; sy0 = y0; sy1 = y1; for (u16 i = 0; i < 8; i++) star[i].age = 99; }
void stars(u16 pal)
{
    static const u8 shape[12] = { 0, 1, 2, 3, 3, 2, 2, 1, 1, 0, 0, 0 }; static const u16 t[4] = { SPR_STAR0, SPR_STAR1, SPR_STAR2, SPR_STAR3 };
    while (glint < GLINTS && glints[glint * 3] <= (s16) now)
    {
        if (glints[glint * 3] + 8 > (s16) now) { u16 i = star_next++ & 7; star[i].x = sx0 + (u32) rnd() * (sx1 - sx0) / 65536; star[i].y = sy1 - (s32) CLAMP(glints[glint * 3 + 1], 0, 95) * (sy1 - sy0) / 96; star[i].age = 0; }
        glint++;
    }
    for (u16 i = 0; i < 8; i++) if (star[i].age < 48) { sprite(star[i].x - 8, star[i].y - 8, SPRITE_SIZE(2, 2), PRIO | PAL(pal) | (T_SPR + t[shape[star[i].age >> 2]])); star[i].age++; }
}

// ---- the room ---------------------------------------------------------------------------------------------------------------------
#define T_TV 881                                        // a drawing board of 40 x 8 tiles behind the glass
static void room_send(const Room* r)                    // row by row, so that a picture that is only half there still is a clean cut
{
    for (u16 i = 0; i < 22; i++) { queue((u8*) r->tiles + i * 1280, 32 + i * 1280, 1280); put_map(r->map + i * 40, V_PLANE_B, 0, i, 40, 1); }
}
static void room_colours(const u16* p) { set_pal(0, p, 48); cram[0] = 0; }
static void tv_colours(void)
{
    sprite_colours(3); cram[61] = RGB(3, 2, 0); cram[62] = RGB(7, 5, 2); cram[63] = RGB(2, 6, 3);
}
static s16 tv_shift;                                    // the board stands on whole tiles, the glass doesn't
static u16 loud(void) { u16 l = AT(lv_voice), a = AT(lv_left), b = AT(lv_right); return l + (a >> 1) + (b >> 1); }
static void tv_lines(const s16* g, u16 zoomed)           // the tones as they are: three waves with the proportions of their pitches
{
    static u16 ph[3]; u16 x = CLAMP(g[0], 0, 319) >> 1, n = (g[0] < 0 ? g[2] + g[0] : g[2]) >> 1; if (x + n > 160) n = 160 - x;
    u16 lv[3] = { AT(lv_voice), AT(lv_left), AT(lv_right) }; static const u16 cycles[3] = { 1536, 2485, 1920 }; static const u8 edge[3] = { 0x55, 0xDD, 0x44 }, core[3] = { 0x33, 0xEE, 0xFF };
    static u16 px = 0, pn = 0; u16 room = g[3] / 5; if (room > 24) room = 24;
    if (pn) for (u16 i = 0; i < 3; i++) canvas_wave_erase(old[i], px, pn);
    s16 vib = (AT(vibrato) * SIN(now * 24)) >> 9;
    for (s16 i = 2; i >= 0; i--) if (lv[i] || i == 0) { ph[i] += 700 + i * 260; canvas_wave(old[i], x, n, 32 + (i == 0 ? vib : 0), ph[i], (u32) cycles[i] * 128 / (g[2] >> 1), lv[i] * room >> 6, lv[i] ? edge[i] : 0x44, lv[i] ? core[i] : 0x55); } else memset(old[i], 255, sizeof old[i]);
    px = x; pn = n; canvas_send(x >> 2, ((x + n + 3) >> 2) - (x >> 2)); (void) zoomed;
}
static void led(s16 x, s16 y) { sprite(x - 4, y - 4, SPRITE_SIZE(1, 1), PRIO | PAL(3) | (T_SPR + SPR_LED)); }
static void tv_place(const s16* g) { s16 mid = g[1] + g[3] / 2; tv_shift = 32 - mid + 32 * 0; for (u16 i = 0; i < 20; i++) vscroll[i][0] = tv_shift; }

static void room_at_night(void)                         // 0:00
{
    clean(); sky_is(238, 6, 292, 44); room_send(&zooms[0]); memset(old, 255, sizeof old); canvas_open(40, 8, T_TV, V_PLANE_A, 0, 0, PAL(3)); queue_wait(); tv_colours(); fade = 8; s16 k = 0; u16 tv = 0; const s16* g = zoom_glass;
    tv_place(g);
    while (now < FR(15.75))
    {
        s16 want = now < FR(13.7) ? 0 : (now - FR(13.7)) / 8; if (want >= ZOOMS) want = ZOOMS - 1;
        if (want != k && queue_empty()) { k = want; g = zoom_glass + k * 4; room_send(&zooms[k]); tv_place(g); }
        u16 l = now < FR(.8) ? 0 : 2 + loud() * 13 / 64; if (l > 15) l = 15; if (l > tv) tv++; else if (l < tv && (frames & 1)) tv--;
        u16 moon = now < 40 ? 0 : (now - 40) / 28; if (moon > 4) moon = 4;
        room_colours(night_pal + (moon * 16 + tv) * 48);
        if (now > FR(.8) && (queue_empty() || k)) tv_lines(g, k);
        if (now > 15 && zoom_led[k * 2 + 1] < 170) led(zoom_led[k * 2], zoom_led[k * 2 + 1]);
        if (k < 4) stars(3);
        if (now > FR(15.55)) fade = 4;
        NEXT(); if (!queue_empty() && !k) { keep_sprites = TRUE; NEXT(); }
    }
}

// ---- its circles ------------------------------------------------------------------------------------------------------------------------
static Dots dots[4]; static struct { s16 x, y, r; u16 age, turn; bool on; u8 c; } bell[4]; static u16 bell_then; static u16 bell_next;
static void bells_tick(bool draw, u8 keep)              // every bell is a ring with 3, 5, 8 and 13 lobes; the higher they are, the sooner they fade
{
    static const s16 where[3] = { 62, 128, 194 }; static u16 slot;
    while (bell_next < BELLS && bells[bell_next * 5] <= (s16) now)
    {
        const s16* b = bells + bell_next++ * 5; if (b[3] || b[0] + 30 < (s16) now) continue;
        u16 i = slot++ & 3; ring_erase(&dots[i], keep); bell[i].on = TRUE; bell[i].x = where[b[2]] + (s16)(rnd() & 15) - 8; bell[i].y = CLAMP(118 - ((b[1] - 40) * 3 >> 2), 48, 112); bell[i].r = CLAMP(46 - (b[1] >> 3), 24, 42); bell[i].age = 0; bell[i].turn = rnd() & 255; bell[i].c = slot & 1;
    }
    u16 gone = now - bell_then; bell_then = now; for (u16 i = 0; i < 4; i++) if (bell[i].on)
    {
        bell[i].age += gone > 8 ? 1 : gone; u16 a = bell[i].age; ring_erase(&dots[i], keep); if (a > 300 || !draw) { bell[i].on = FALSE; continue; }
        // every partial swings and dies at its own speed: the many small lobes first, the three large ones last
        s16 h = bell[i].r, l[4]; l[0] = (h * (300 - a) / 1000 * COS(a * 3)) >> 7; l[1] = a < 220 ? (h * (220 - a) / 1000 * COS(a * 5)) >> 7 : 0; l[2] = a < 140 ? (h * (140 - a) / 900 * COS(a * 8)) >> 7 : 0; l[3] = a < 80 ? (h * (80 - a) / 700 * COS(a * 13)) >> 7 : 0;
        u8 c = a < 50 ? 3 : a < 150 ? 2 : 1; if (bell[i].c) c += 3; if (a < 9) c = 7;
        ring_draw(&dots[i], bell[i].x, bell[i].y, a < 12 ? h * (a + 4) / 16 : h + (a >> 5), l, bell[i].turn + (a >> 3), c * 0x11);
    }
}
static void put_dot(u16 x, u16 y, u8 c) { u16 o = (x >> 3) * 640 + ((x >> 1) & 3) + y * 4; canvas[o] = (canvas[o] & (x & 1 ? 0xF0 : 0x0F)) | (x & 1 ? c : c << 4) | (canvas[o] & (x & 1 ? 0x07 : 0x70)); }
#define R1 43                                           // the two circles; their sizes too are a golden ratio apart
#define R2 27
static void pen_at(u16 a, u16 b, s16* x, s16* y)
{
    *x = 128 * 16 + ((R1 * COS(a >> 8) + R2 * COS(b >> 8)) >> 3); *y = 80 * 16 + ((R1 * SIN(a >> 8) - R2 * SIN(b >> 8)) >> 3);
}
static void circles_seen(u16 a, s16 px, s16 py)          // the smaller circle rides on the larger one
{
    s16 cx = 160 + (R1 * COS(a >> 8) >> 7), cy = 88 + (R1 * SIN(a >> 8) >> 7); u16 t = PAL(3) | (T_SPR + SPR_ARC);
    sprite(32 + px - 8, 8 + py - 8, SPRITE_SIZE(2, 2), PRIO | PAL(3) | (T_SPR + SPR_PEN)); sprite(cx - 4, cy - 4, SPRITE_SIZE(1, 1), PRIO | PAL(3) | (T_SPR + SPR_DOT)); sprite(156, 84, SPRITE_SIZE(1, 1), PRIO | PAL(3) | (T_SPR + SPR_DOT));
    sprite(cx - 32, cy - 32, SPRITE_SIZE(4, 4), t); sprite(cx, cy - 32, SPRITE_SIZE(4, 4), t | 0x800); sprite(cx - 32, cy, SPRITE_SIZE(4, 4), t | 0x1000); sprite(cx, cy, SPRITE_SIZE(4, 4), t | 0x1800);
}
static void sines(void)                                 // 0:16
{
    clean(); sky_is(8, 10, 312, 160); memset(bell, 0, sizeof bell); for (u16 i = 0; i < 4; i++) dots[i].n = 0;
    canvas_open(32, 20, 1, V_PLANE_A, 4, 1, PAL(0)); queue(title_tiles, 700 * 32, TITLE_N * 32); queue_wait();
    static u16 map[40]; for (u16 r = 0; r < 22; r++) { for (u16 c = 0; c < 40; c++) map[c] = title_map[r * 40 + c] + 700; put_map(map, V_PLANE_B, 0, r, 40, 1); queue_wait(); }
    sprite_colours(3); cram[49] = RGB(1, 1, 2);
    static const u16 ink[8] = { 0, RGB(0, 1, 3), RGB(0, 3, 5), RGB(3, 6, 7), RGB(2, 0, 3), RGB(5, 2, 4), RGB(7, 5, 4), RGB(7, 7, 7) }; for (u16 i = 1; i < 8; i++) { cram[i] = ink[i]; cram[i + 8] = blend(ink[i], RGB(7, 7, 7), 6); }
    cram[8] = RGB(1, 2, 4); fade = 8; u16 a = 0, b = 0; s16 x = 0, y = 0;
    while (now < FR(45.9))
    {
        for (u16 g = 0; g < 5; g++)                     // the title writes itself, and goes
        {
            s16 u = ((s16) now - (s16)(FR(21.6) + g * 16)) / 2; if (now > FR(26.4)) u = 16 - ((s16) now - (s16) FR(26.4)) / 3; u = CLAMP(u, 0, 16);
            cram[17 + g * 3] = scale(RGB(1, 1, 3), u); cram[18 + g * 3] = scale(RGB(3, 4, 6), u); cram[19 + g * 3] = scale(RGB(7, 7, 7), u);
        }
        bells_tick(now < FR(45.5), 0x88);
        if (now > FR(28.0) && now < FR(44.5))
        {   // 1 : 1.618. After any number of turns the pen is somewhere else than it began
            for (u16 i = 0; i < 6; i++) { a += 110; b += 178; pen_at(a, b, &x, &y); put_dot(x >> 4, y >> 4, 8); }
            if (now < FR(43.5)) circles_seen(a, x >> 4, y >> 4);
        }
        if (now > FR(43.5)) cram[8] = scale(RGB(1, 2, 4), CLAMP((FR(45.7) - now) / 8, 0, 16)); else if (now > FR(28)) cram[8] = blend(RGB(1, 2, 4), RGB(2, 5, 6), AT(lv_light) >> 2);
        stars(3); canvas_send(0, 32); NEXT(); while (!queue_empty()) { keep_sprites = TRUE; NEXT(); }
    }
}

// ---- breath --------------------------------------------------------------------------------------------------------------------------------
static struct { u16 x; s16 dx, off; } flake[40];
static void breath(void)                                // 0:46
{
    clean(); sky_is(8, 6, 312, 170); memset(old, 255, sizeof old); canvas_open(32, 20, 1, V_PLANE_A, 4, 1, PAL(0)); static u16 map[64];
    for (u16 r = 0; r < 22; r++) { for (u16 c = 0; c < 64; c++) map[c] = PAL(1) | (T_EXTRA + (rnd() & 15)) | (rnd() & 0x1800); put_map(map, V_PLANE_B, 0, r, 64, 1); queue_wait(); }
    sprite_colours(3); for (u16 i = 0; i < 40; i++) { flake[i].x = rnd() & 511; flake[i].dx = (rnd() & 3) - 1; flake[i].off = (rnd() % 176) - 88; }
    static const s16 at[4] = { 134, 98, 62, 26 }; u16 phase[4] = { 0, 9000, 21000, 40000 }; s16 amp[4] = { 0 }; u16 snow = 0; fade = 8;
    while (now < FR(91.75))
    {
        u16 k = now < STRING_FROM ? 0 : (now - STRING_FROM) >> 1; if (k >= STRING_N) k = STRING_N - 1;
        const u8 lv[4] = { AT(lv_voice), AT(lv_left), AT(lv_right), AT(lv_light) }; static const u16 warm[4] = { RGB(7, 5, 2), RGB(7, 4, 3), RGB(6, 4, 6), RGB(4, 6, 7) }; u16 n[4];
        for (u16 i = 0; i < 4; i++) canvas_wave_erase(old[i], 0, 128);
        for (u16 i = 0; i < 4; i++)
        {   // n half waves from post to post. Only a whole number reaches the other side
            n[i] = string_n[i * STRING_N + k]; if (i == 3 && now < FR(58.1)) n[i] = 1536; bool sounds = now > (u16)(FR(47) + i * FR(3.1) + (i == 3 ? FR(1.9) : 0)); phase[i] += 380 + n[i] / 2; s16 c = COS(phase[i] >> 8), want = sounds ? 3 + (lv[i] >> 2) : 0; if (want > 13) want = 13; if (amp[i] < want) amp[i]++; else if (amp[i] > want) amp[i]--;
            s16 v = amp[i] * c >> 7; u16 p0 = v < 0 ? 0x8000 : 0; if (v < 0) v = -v; canvas_wave(old[i], 0, 128, at[i], p0, n[i], v, (1 + 2 * i) * 0x11, (2 + 2 * i) * 0x11);
            s16 miss = ((n[i] + 128) & 255) - 128; if (miss < 0) miss = -miss; u16 near = miss > 96 ? 0 : 16 - miss / 6; if (!sounds) near = 0; u16 col = blend(RGB(2, 3, 6), warm[i], near); u16 lit = sounds ? 12 + (lv[i] >> 3) : 8; if (lit > 16) lit = 16; cram[2 + 2 * i] = scale(col, lit); cram[1 + 2 * i] = scale(col, lit >> 1);
            if (near > 14) sprite(33 + 256 - 5, 8 + at[i] - 4, SPRITE_SIZE(1, 1), PAL(3) | (T_SPR + SPR_DOT));
        }
        for (u16 i = 0; i < 6; i++) { sprite(27, i * 32 - 8, SPRITE_SIZE(1, 4), PAL(3) | (T_EXTRA + 19)); sprite(285, i * 32 - 8, SPRITE_SIZE(1, 4), PAL(3) | (T_EXTRA + 19)); }
        // the breath is static, until it has notes to rest on
        u16 b = AT(lv_breath); s16 wide = now < FR(68) ? 64 : now > FR(88.5) ? 0 : 64 - (now - FR(68)) / 19; if (wide < 0) wide = 0; snow = b * wide >> 6;
        cram[17] = scale(RGB(2, 3, 5), snow >> 2); cram[18] = scale(RGB(3, 4, 6), snow >> 2); cram[19] = scale(RGB(6, 7, 7), snow >> 2);
        { u16 r = rnd(); for (u16 i = 0; i < LINES; i++) { r = r * 25173 + 13849; hscroll[i][1] = r >> 6; } }
        u16 many = b > 4 ? 6 + b / 2 : 0; if (many > 38) many = 38;
        for (u16 i = 0; i < many; i++)
        {
            flake[i].x = (flake[i].x + flake[i].dx + (wide > 20 ? (rnd() & 3) : 0)) & 511; u16 s = i & 3, x = flake[i].x >> 1; s16 y = old[s][x >> 1]; if (y == 255) y = at[s]; y += flake[i].off * wide >> 6; sprite(32 + x - 4, 8 + y - 4, SPRITE_SIZE(1, 1), PAL(3) | (T_SPR + (i & 4 ? SPR_DOT : SPR_DUST)));
        }
        stars(3); canvas_send(0, 32); NEXT(); while (!queue_empty()) { keep_sprites = TRUE; NEXT(); }
    }
}
#include "face.inc"
#include "world.inc"

void film(void)
{
        #define SCENE(f, end) if (now < FR(end)) f
    SCENE(room_at_night(), 15); SCENE(sines(), 45); SCENE(breath(), 91); SCENE(face(FR(91.95), FR(133.7)), 133); SCENE(flight(), 165); SCENE(face(FR(165.9), FR(193.45)), 193);
    SCENE(somebody_comes(), 205); SCENE(it_closes(), 217); SCENE(voice(FR(217.8), FR(229.5), TRUE), 229); SCENE(listener(FR(229.6), FR(238.3), 3, 11), 238); SCENE(voice(FR(238.4), FR(250.7), FALSE), 250); SCENE(listener(FR(250.8), FR(290.6), 12, 31), 290); credits();
}
