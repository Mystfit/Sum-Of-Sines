// ---- the flight: the lines stay, the ground changes --------------------------------------------------------------------------------------------
#define T_STRIP 1
#define T_LAND 385
typedef struct { const u32* tiles; const u16 *far, *near, *pal; u16 n; } Land;
static const Land lands[4] = { { sea_tiles, sea_far, sea_near, sea_pal, SEA_N }, { hills_tiles, hills_far, hills_near, hills_pal, HILLS_N }, { houses_tiles, houses_far, houses_near, houses_pal, HOUSES_N }, { clouds_tiles, clouds_far, clouds_near, clouds_pal, CLOUDS_N } };
static u8 column[2][192];
static s16 note_y(u8 p) { s16 y = 45 - ((s16) p - 76) * 27 / 64; return CLAMP(y, 2, 45); }
static void flight(void)                                // 2:14
{
    clean(); sky_is(8, 4, 312, 60); static const u16 change[5] = { FR(134.0), FR(143.0), FR(151.0), FR(158.0), FR(165.9) };
    { static u16 m[64]; for (u16 r = 0; r < 6; r++) { queue_wait(); for (u16 c = 0; c < 64; c++) m[c] = PRIO | PAL(2) | (T_STRIP + c * 6 + r); put_map(m, V_PLANE_A, 0, 5 + r, 64, 1); } queue_wait(); }
    clear_tiles(T_STRIP * 32, 384 * 32); sprite_colours(2); cram[45] = RGB(1, 2, 4); cram[46] = RGB(3, 5, 6); cram[47] = RGB(6, 4, 1); queue_wait(); memset(column, 0, sizeof column);
    u16 at = 0, land = 9, light = 0; s16 y[3] = { 40, 40, 40 }; u16 was[3] = { 0 }; u16 flick[3] = { 16, 12, 14 }; fade = 8;
    while (now < change[4])
    {
        u16 want = 0; while (want < 3 && now >= change[want + 1]) want++;
        s16 left = (s16) change[want + 1] - (s16) now; if (land == want && left < 32) light = left > 0 ? left >> 1 : 0; else if (land == want && light < 16 && (frames & 1)) light++;
        if (land != want && (land == 9 || light == 0) && queue_empty())
        {   // only the ground is exchanged
            light = 0; for (u16 i = 0; i < 32; i++) cram[i] = 0; for (u16 i = 48; i < 64; i++) cram[i] = 0;
            land = want; const Land* l = &lands[land]; queue(l->tiles, T_LAND * 32, l->n * 32); put_map(l->far, V_PLANE_B, 0, 0, 64, 22); put_map(l->near, V_PLANE_A, 0, 13, 64, 9);
        }
        if (land < 4 && queue_empty())
        {
            const u16* p = lands[land].pal; for (u16 i = 1; i < 16; i++) { cram[i] = scale(p[i], light); cram[16 + i] = scale(p[16 + i], light); cram[48 + i] = scale(p[48 + i], light); }
            if (land == 2) for (u16 i = 0; i < 3; i++) { if (!(rnd() & 7)) flick[i] = 9 + (rnd() & 7); cram[29 + i] = scale(RGB(2, 5, 7), light * flick[i] >> 4); }        // somebody is up late, in front of a television
        }
        // the voice writes its own horizon; the two inner voices hold their notes across the change
        at += 2; u16 px = at + 214, col = (px >> 3) & 63, b = (px >> 1) & 3; u8* c = column[col & 1]; if (b == 0) memset(c, 0, 192);
        const u8 lv[3] = { AT(lv_left), AT(lv_right), AT(lv_voice) }, pi[3] = { AT(pitch_left), AT(pitch_right), AT(pitch_voice) };
        for (u16 i = 0; i < 3; i++) if (lv[i] > 5)
        {
            s16 to = note_y(pi[i]) * 4; if (i == 2) { lfo_phase += 6080; to += SIN(lfo_phase >> 8) * (s16) AT(vibrato) >> 9; }
            if (!was[i]) y[i] = to; s16 d = to - y[i]; y[i] = d > 24 || d < -24 ? y[i] + (d >> 1) : to; u16 q = CLAMP(y[i] >> 2, 1, 46); u8* p = c + b + q * 4;
            u16 o = was[i]; was[i] = q; if (!o) o = q; if (o > q) { u16 t = o; o = q; q = t; } p = c + b + o * 4; q -= o;            // from the last height to this one, without a gap
            if (i == 2) { p[-4] = 0xFF; if (lv[2] > 40 && o > 2) p[-8] = 0xFF; for (;; p += 4) { p[0] = 0x33; if (!q--) break; } p[4] = 0xFF; } else { for (;; p += 4) { p[0] = 0xEE; if (!q--) break; } p[4] = 0xDD; }
        } else was[i] = 0;
        queue(c, (T_STRIP + col * 6) * 32, 192); if (b == 0) clear_tiles((T_STRIP + ((col + 14) & 63) * 6) * 32, 192);          // what was written there 512 pixels ago
        if (lv[2] > 5) sprite(214 - 8 + 1, 40 + (y[2] >> 2) - 8, SPRITE_SIZE(2, 2), PRIO | PAL(2) | (T_SPR + SPR_PEN));
        // everything moves at the speed of its distance
        u16 i = 0; s16 far = -(at >> 4), a = -at; for (; i < 92; i++) { hscroll[i][0] = a; hscroll[i][1] = land == 0 ? 0 : far; }
        if (land == 0) { const s8* w = wave_tab + (2 << 8); u16 s = 0, f = at * 3; for (; i < LINES; i++) { s += 5; hscroll[i][1] = -((u32) at * (24 + s) >> 8) + w[(u8)(i * 23 + f)]; hscroll[i][0] = w[(u8)(i * 41 + f)] + w[(u8)(i * 17 - (at << 1))]; } for (u16 j = 88; j < 92; j++) hscroll[j][0] = 0; }
        else { s16 m = -(at >> 3), m2 = -(at * 3 >> 3); s16 n = land == 3 ? -at : -(at * 3 >> 2); u16 cut = land == 1 ? 104 : 200; for (; i < LINES; i++) { hscroll[i][1] = land == 3 ? -(s16)((u32) at * (i - 60) >> 8) : i < cut ? m : m2; hscroll[i][0] = i < 96 ? a : n; } (void) m2; if (land == 1) for (i = 92; i < LINES; i++) hscroll[i][1] = m; if (land == 3) for (i = 92; i < LINES; i++) hscroll[i][1] = m2; }
        stars(2); if (now > change[4] - 8) fade = change[4] - now; NEXT();
    }
}

// ---- 3:13, silence. Then what still works: the first bell -----------------------------------------------------------------------------------------
static void somebody_comes(void)
{
    clean(); sprite_colours(3); fade = 8;
    for (u16 i = 0; i < 46; i++)                        // a picture tube that is switched off
    {
        u16 w = i < 14 ? 14 - i : 0; for (u16 k = 0; k < w; k++) sprite(160 + (s16) k * 8 - (s16) w * 4, 84, SPRITE_SIZE(1, 1), PAL(3) | (T_EXTRA + 18)); if (!w) sprite(156, 84, SPRITE_SIZE(1, 1), PAL(3) | (T_SPR + (i < 30 ? SPR_DOT : SPR_DUST))); NEXT();
    }
    clean(); sky_is(238, 6, 292, 44); room_send(&zooms[0]); canvas_open(40, 8, T_TV, V_PLANE_A, 0, 0, PAL(3)); queue_wait(); tv_colours(); const s16* g = zoom_glass; tv_place(g); Dots ring; ring.n = 0; fade = 8; u16 q = 0; bool open = FALSE;
    while (now < FR(200.5))
    {
        s16 a = (s16) now - (s16) FR(195.0); ring_erase(&ring, 0); u16 tv = 0;
        if (a >= 0 && a < 330) { s16 l[4] = { (6 * COS(a * 5) >> 7) * (330 - a) / 330, a < 250 ? (4 * COS(a * 8) >> 7) * (250 - a) / 250 : 0, a < 170 ? (3 * COS(a * 13) >> 7) : 0, a < 100 ? (3 * COS(a * 21) >> 7) : 0 }; ring_draw(&ring, g[0] + g[2] / 2, 32, a < 6 ? 6 + a : 13, l, a >> 2, a < 40 ? 0x33 : a < 200 ? 0x22 : 0x11); tv = a < 100 ? 3 : a < 180 ? 2 : a < 250 ? 1 : 0; }
        if (now > FR(197.4) && !open) { open = TRUE; q = 4; room_send(&door); } if (open && q < 15 && queue_empty()) q++;      // light in the door
        if (open) room_colours(door_pal + (q * 4 + CLAMP(tv, 0, 3)) * 48); else room_colours(night_pal + (3 * 16 + tv * 2) * 48); u16 in = CLAMP(((s16) now - (s16) FR(194.3)) / 3, 0, 8); fade = in; canvas_send(g[0] >> 3, (g[2] >> 3) + 2); led(zoom_led[0], zoom_led[1]); stars(3); NEXT();
    }
    clean(); sky_is(262, 4, 316, 30); room_send(&sit); memset(old, 255, sizeof old); static const s16 glass[4] = SIT_GLASS, at[2] = SIT_LED; canvas_open(40, 8, T_TV, V_PLANE_A, 0, 0, PAL(3)); queue_wait(); tv_colours(); tv_place(glass); fade = 8; u16 tv = 2;
    while (now < FR(205.6)) { u16 l = 2 + loud() * 9 / 64; if (tv < l) tv++; else if (tv > l && (frames & 1)) tv--; room_colours(sit_pal + (2 * 16 + tv) * 48); tv_lines(glass, 1); led(at[0], at[1]); stars(3); NEXT(); if (!queue_empty()) { keep_sprites = TRUE; NEXT(); } }
}

static void it_closes(void)                             // 3:26. The same two circles, now 5 : 3
{
    clean(); sky_is(8, 10, 312, 160); canvas_open(32, 20, 1, V_PLANE_A, 4, 1, PAL(0)); sprite_colours(3); cram[49] = RGB(2, 2, 2); static const u16 ink[7] = { RGB(1, 1, 0), RGB(3, 2, 1), RGB(7, 5, 2), RGB(1, 1, 2), RGB(3, 3, 4), RGB(7, 6, 5), RGB(7, 7, 7) }; for (u16 i = 1; i < 8; i++) cram[i] = cram[i + 8] = ink[i - 1];
    fade = 8; u32 a = 0, b = 0; u16 i = 0; s16 x = 0, y = 0, x0, y0; pen_at(0, 0, &x0, &y0); u16 flash = 0; Dots wave[2]; wave[0].n = wave[1].n = 0;
    while (now < FR(217.6))
    {
        if (i < 1584) { for (u16 k = 0; k < 6; k++, i++) { a += 31775; b += 52958; pen_at(a >> 8, b >> 8, &x, &y); put_dot(x >> 4, y >> 4, 8); } circles_seen(a >> 8, x >> 4, y >> 4); sprite(32 + (x0 >> 4) - 4, 8 + (y0 >> 4) - 4, SPRITE_SIZE(1, 1), PAL(3) | (T_SPR + SPR_DOT)); if (i >= 1584) flash = 1; }
        u16 v = AT(lv_voice); if (flash && flash < 400) flash++;
        cram[8] = flash && flash < 34 ? blend(RGB(7, 7, 7), RGB(7, 5, 2), flash >> 1) : flash ? blend(RGB(4, 2, 1), RGB(7, 6, 3), v >> 2) : blend(RGB(3, 2, 1), RGB(6, 4, 2), v >> 2);
        for (u16 k = 0; k < 2; k++) { ring_erase(&wave[k], 0x88); u16 t = flash > k * 22 ? flash - k * 22 : 0; if (t && t < 60) { static const s16 none[4] = { 0 }; ring_draw(&wave[k], 128, 80, 14 + t * 2, none, 0, t < 20 ? 0x33 : t < 40 ? 0x22 : 0x11); } }
        stars(3); if (now > FR(217.2)) fade = CLAMP((FR(217.6) - now) / 3, 0, 8); canvas_send(0, 32); NEXT(); while (!queue_empty()) { keep_sprites = TRUE; NEXT(); }
    }
}

// ---- somebody listens ------------------------------------------------------------------------------------------------------------------------------
static void mini_send(u16 k, u16 slot, s16 col)
{
    static u16 m[13]; u16 t = T_TV + slot * 130; queue(mini_tiles + k * 130 * 8, t * 32, 130 * 32); for (u16 r = 0; r < 10; r++) { queue_wait(); for (u16 c = 0; c < 13; c++) m[c] = PAL(3) | (t + r * 13 + c); put_map(m, V_PLANE_A, col, r, 13, 1); }
}
static void listener(u16 from, u16 to, u16 day0, u16 day1)       // 3:50, and from 4:11 to the end
{
    clean(); while (now + 9 < from) NEXT(); bool end = to > FR(280); sky_is(262, 4, 316, 30); room_send(&sit); static const s16 glass[4] = SIT_GLASS, at[2] = SIT_LED; tv_colours(); lfo_seek(); shake = 0;
    s16 col = glass[0] >> 3, dx = glass[0] - (col << 3) + (glass[2] - 104) / 2; u16 slot = 0, k = 0, tv = 3; mini_send(0, 0, col); for (u16 i = 0; i < 20; i++) vscroll[i][0] = -(glass[1] - (80 - glass[3]) / 2); queue_wait(); fade = 8; bool lines = FALSE, off = FALSE;
    while (now < to)
    {
        u16 v = AT(lv_voice), l = loud(); u16 day = day0 + (u32)(now - from) * (day1 - day0) / (end ? FR(280) - from : to - from); if (day > day1) day = day1;
        u16 want = off ? 0 : (lines ? 1 : 3) + l * 9 / 64; if (tv < want) tv++; else if (tv > want && (frames & 1)) tv--; room_colours(sit_pal + (day * 16 + tv) * 48);
        lfo_phase += lfo_step; u16 amp = shake_for(AT(vibrato)); if (shake < (s16) amp * 8) shake++; else if (shake > 0) shake--;
        if (!lines)
        {
            u16 m = AT(lv_mouth); if (now > FR(272.0)) m = 6 + CLAMP((now - FR(272.0)) / 40, 0, 5); if (m != k && queue_empty()) { k = m; slot ^= 1; mini_send(k, slot, col); }
            wobble(shake >> 4 ? 1 : 0, lfo_line, 0); for (u16 i = 0; i < LINES; i++) { hscroll[i][0] += dx; hscroll[i][1] = 0; }
            u16 gone = now > FR(272.5) ? CLAMP((now - FR(272.5)) / 14, 0, 16) : 0, lit = 11 + (v >> 3); if (lit > 16) lit = 16; u16 string = blend(RGB(1, 2, 4), RGB(7, 5, 2), v >> 2);
            for (u16 i = 1; i < 7; i++) cram[48 + i] = blend(scale(blend(RGB(3, 1, 1), RGB(7, 6, 3), i * 16 / 6), lit), string, gone); cram[61] = blend(RGB(7, 3, 2), string, gone); cram[60] = RGB(7, 7, 7); cram[62] = RGB(1, 4, 7); cram[63] = string;
            if (now > FR(276.3))
            {   // the lines were always there
                lines = TRUE; hscroll_all(0, 0); fill_map(V_PLANE_A, 0, 12, 0); memset(old, 255, sizeof old); canvas_open(40, 8, T_TV, V_PLANE_A, 0, 0, PAL(3)); tv_colours(); tv_place(glass);
            }
        }
        else if (now < FR(287.6)) { tv_lines(glass, 1); if (now > FR(286.6)) { cram[52] = scale(RGB(0, 2, 4), CLAMP((FR(287.6) - now) / 4, 0, 16)); cram[53] = scale(RGB(1, 5, 6), CLAMP((FR(287.6) - now) / 4, 0, 16)); } }
        else off = TRUE;
        led(at[0], at[1]); stars(3); if (end && now > FR(289.2)) fade = CLAMP((to - now) / 9, 0, 8); NEXT(); if (!queue_empty() && lines) { keep_sprites = TRUE; NEXT(); }
    }
}

// ---- credits, in silence. The light stays on ---------------------------------------------------------------------------------------------------------
static bool start_pressed(void)                         // SGDK's joypad code would switch interrupts off and on again; one button is easily read by hand
{
    #ifdef TEST_RESTART
    if (frames == 200) return TRUE;
    #endif
    vu8* p = (vu8*) 0xA10003; *p = 0; for (vu16 i = 0; i < 4; i++) ; u8 b = *p; *p = 0x40; return !(b & 0x20) && !(b & 0x0C);      // left and right both low: a pad is there
}
static void credits(void)
{
    clean(); for (u16 i = 0; i < 90; i++) NEXT(); sprite_colours(3); fade = 8; *(vu8*) 0xA10009 = 0x40;
    for (u16 c = 0; c < CARDS; c++)
    {
        for (u16 i = 17; i < 32; i++) cram[i] = 0;
        queue(cards[c].tiles, 32, cards[c].n * 32); static u16 m[40]; for (u16 r = 0; r < 22; r++) { queue_wait(); for (u16 x = 0; x < 40; x++) { u16 t = cards[c].map[r * 40 + x]; m[x] = (t & 0x7FF) ? t + 1 : 0; } put_map(m, V_PLANE_B, 0, r, 40, 1); }
        queue_wait(); frames = 0; u16 stay = c == 3 ? 520 : 330; bool last = c == CARDS - 1;
        while (last || frames < stay)
        {
            for (u16 g = 0; g < 5; g++) { s16 u = CLAMP((s16)(frames - 16 * g) / 3, 0, 16); if (!last && frames > stay - 50) u = CLAMP((s16)(stay - 2 - frames) / 3, 0, 16); cram[17 + g * 3] = scale(RGB(1, 1, 3), u); cram[18 + g * 3] = scale(RGB(3, 4, 5), u); cram[19 + g * 3] = scale(RGB(7, 7, 7), u); }
            led(160, 168); NEXT(); if (start_pressed()) SYS_hardReset();
            if (frames > 30000) frames = 1000;
        }
        for (u16 i = 0; i < 20; i++) { led(160, 168); NEXT(); }
    }
}
