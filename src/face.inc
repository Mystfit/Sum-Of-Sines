// ---- the face ------------------------------------------------------------------------------------------------------------------------------
typedef struct { const Pose* pose; const u32* strings; u16 poses, nstr, first[2], body, mouth, eyes; } Head;
static const Head whole = { full, full_strings, FULL_POSES, FULL_NSTR, { FULL_SLOT0, FULL_SLOT1 }, FULL_BODY, FULL_MOUTH, FULL_EYES };
static const Head thin = { few, few_strings, FEW_POSES, FEW_NSTR, { FEW_SLOT0, FEW_SLOT1 }, FEW_BODY, FEW_MOUTH, FEW_EYES };
static struct { const Head* h; u16 slot, pose, mouth, eyes, since; } me;

static void show(const Pose* p, u16 mouth, u16 eyes)      // the next position goes to the slot that isn't seen, the map last
{
    const Head* h = me.h; me.slot ^= 1; u16 t = h->first[me.slot]; queue(p->tiles, t * 32, p->n * 32);
    if (p->mouths) { queue(p->mouths + mouth * h->mouth * 8, (t + h->body) * 32, h->mouth * 32); queue(p->eyes + eyes * h->eyes * 8, (t + h->body + h->mouth) * 32, h->eyes * 32); }
    put_map(p->map + me.slot * 880, V_PLANE_A, 0, 0, 40, 22); me.mouth = mouth; me.eyes = eyes; me.since = 0;
}
static void head_open(const Head* h) { me.h = h; me.slot = 1; queue(h->strings, STRINGS * 32, h->nstr * 32); }
static void head_tick(s16 pose, u16 mouth, u16 eyes)
{
    me.since++; if (!queue_empty()) return;
    if (pose != me.pose && me.since > 5) { me.pose += pose > (s16) me.pose ? 1 : -1; show(&me.h->pose[me.pose], mouth, eyes); return; }
    u16 t = me.h->first[me.slot] + me.h->body; const Pose* p = &me.h->pose[me.pose];
    if (eyes != me.eyes) { me.eyes = eyes; queue(p->eyes + eyes * me.h->eyes * 8, (t + me.h->mouth) * 32, me.h->eyes * 32); }
    if (mouth != me.mouth && me.since > 2) { me.mouth = mouth; queue(p->mouths + mouth * me.h->mouth * 8, t * 32, me.h->mouth * 32); }
}
static u16 blink(void)                                  // 0 closed, 1 half, 2 open
{
    static u16 wait = 200; if (wait) wait--; else wait = 130 + (rnd() & 255); return wait > 9 ? 2 : wait > 6 || wait < 3 ? 1 : 0;
}

// The chip has one LFO for all of its channels, and the screen has one wobble for all of its lines. The beam needs 1/60 s for a picture, so at 5.6
// Hz the whole face sways, and at 72 Hz there is more than one wave from top to bottom: vibrato has become shape.
static u16 lfo_phase, lfo_i, lfo_step, lfo_line; static s16 shake;
static void lfo_seek(void) { lfo_i = 0; while (lfo_i + 1 < LFO_N && lfo[(lfo_i + 1) * 3] <= now) lfo_i++; lfo_step = lfo[lfo_i * 3 + 1]; lfo_line = lfo[lfo_i * 3 + 2]; }
static u16 shake_for(u16 cents) { return cents < 3 ? 0 : cents < 8 ? 1 : cents < 21 ? 2 : cents < 50 ? 3 : 6; }
static void wobble(u16 amp, u16 per_line, u16 other)
{
    if (amp > 39) amp = 39;
    const s8 *t = wave_tab + (amp << 8), *u = wave_tab + (other << 8); u16 p = lfo_phase; for (u16 i = 0; i < LINES; i++) { hscroll[i][0] = t[p >> 8]; hscroll[i][1] = -u[p >> 8]; p += per_line; }
}

static u8 past[32]; static u16 past_at;
static void string_light(u16 level, u16 dark, u16 bright)     // the strings carry the voice away from the head
{
    past_at = (past_at - 1) & 31; past[past_at] = level; for (u16 i = 0; i < 15; i++) cram[17 + i] = blend(dark, bright, CLAMP((past[(past_at + i * 2) & 31] >> 2) - (i >> 2), 0, 16));
}
static void skin(u16 dark, u16 middle, u16 bright, u16 lit, u16 lip, u16 white, u16 iris, u16 string)
{
    for (u16 i = 0; i < 7; i++) cram[34 + i] = scale(i < 3 ? blend(dark, middle, i * 16 / 3) : blend(middle, bright, (i - 3) * 16 / 3), lit); cram[33] = 0; cram[41] = scale(lip, lit * 9 >> 4); cram[42] = scale(lip, lit); cram[43] = scale(white, lit * 10 >> 4); cram[44] = scale(white, lit); cram[45] = iris; cram[46] = scale(lip, 4); cram[47] = string;
}
#define T_HALO 880
static void halo_map(void) { static u16 m[40]; for (u16 r = 0; r < 22; r++) { for (u16 c = 0; c < 20; c++) { m[c] = T_HALO + r * 20 + c; m[39 - c] = m[c] | 0x800; } put_map(m, V_PLANE_B, 0, r, 40, 1); queue_wait(); } }
static void halo_light(u16 at, u16 level, u16 colour)     // waves that leave the head: only the palette moves
{
    static const u8 bump[15] = { 16, 13, 9, 6, 4, 2, 1, 0, 0, 0, 0, 1, 3, 7, 12 }; for (u16 i = 0; i < 15; i++) cram[1 + i] = scale(colour, bump[(i + 150 - at % 15) % 15] * level >> 4);
}

// What the fault does to the choir: pieces of it are repeated (start, length, times, in hundredths of a second), or missing. The picture suffers the same.
static const u16 grain[9][3] = { { 310, 18, 3 }, { 520, 11, 5 }, { 670, 25, 3 }, { 800, 7, 9 }, { 940, 5, 14 }, { 1060, 13, 6 }, { 1170, 4, 24 }, { 1290, 3, 40 }, { 1410, 3, 50 } };
static const u16 gap[4][2] = { { 775, 14 }, { 915, 20 }, { 1030, 24 }, { 1265, 20 } };
static const u16 hiss[7][2] = { { 820, 30 }, { 960, 18 }, { 1070, 24 }, { 1150, 12 }, { 1210, 30 }, { 1280, 12 }, { 1320, 220 } };

static void face(u16 from, u16 to)                      // 1:32, 2:46 and the fault
{
    clean(); while (now + 5 < from) NEXT(); sky_is(6, 6, 314, 60); lfo_seek(); lfo_phase = 0; shake = 0; memset(past, 0, sizeof past);
    head_open(&whole); me.pose = 4; bool first = from < FR(100); show(&full[4], 0, first ? 0 : 2); u16 halo = 99, step = 0, hl = 0, loaded = 99; halo_map(); sprite_colours(3); queue_wait();
    static s16 slab[6]; bool snow = FALSE; fade = 8; s16 aim = 4; memset(slab, 0, sizeof slab);
    while (now < to)
    {
        s16 x = (s16) now - (s16) FR(178); u16 v = AT(lv_voice), cents = AT(vibrato); u32 cs = x > 0 ? (u32) x * 100 / 60 : 0;      // hundredths of a second into the fault
        bool alive = now >= FR(96.6); if (lfo_i + 1 < LFO_N && now >= lfo[(lfo_i + 1) * 3]) lfo_seek();
        // warmth comes with the tremble
        u16 warm = !first ? 16 : alive ? CLAMP((now - FR(96.6)) / 13, 0, 16) : 0;
        u16 dark = blend(RGB(1, 1, 2), RGB(1, 0, 2), warm), middle = blend(RGB(3, 3, 4), RGB(5, 2, 2), warm), bright = blend(RGB(6, 7, 7), RGB(7, 7, 4), warm), lip = blend(RGB(3, 3, 4), RGB(7, 2, 2), warm), white = blend(RGB(4, 4, 5), RGB(7, 7, 7), warm), iris = blend(RGB(2, 2, 3), RGB(1, 3, 7), warm);
        u16 lit = warm ? 11 + (v >> 3) : 13; if (lit > 16) lit = 16;
        if (first && now < FR(95.2)) lit = CLAMP((now - from) / 5 + 6, 0, 12);
        u16 mouth = AT(lv_mouth), eyes = !first ? blink() : now < FR(97.5) ? 0 : now < FR(97.8) ? 1 : blink();
        if (now > FR(110) && now < FR(114.5)) eyes = eyes ? 1 : 0;       // she listens to herself
        if (now > FR(173.4) && now < FR(178)) eyes = now < FR(173.6) || now > FR(177.8) ? 1 : 0;
        if (alive && x < 0)
        {   // the head follows the melody a little, and has a slow life of its own
            aim = 4 + ((SIN(now / 5) + SIN(now / 3 + 60)) * 3 >> 8); if (first && now < FR(100)) aim = 4; if (now > FR(172.6) && !first) aim = 4;
        }
        u16 amp = shake_for(cents); if (!alive) amp = 0; if (shake < (s16) amp * 8) shake++; else if (shake > (s16) amp * 8) shake -= 2; if (shake < 0) shake = 0;
        u16 line = lfo_line;
        if (x < 0)
        {
            lfo_phase += lfo_step; wobble(shake >> 3, line, 0);
            string_light(alive ? v : 26, blend(RGB(1, 1, 2), RGB(0, 1, 3), warm), blend(RGB(3, 3, 4), first ? RGB(3, 5, 7) : RGB(7, 5, 2), warm)); skin(dark, middle, bright, lit, lip, white, iris, cram[17]);
            // a halo with as many lobes as the harmonic that is heard
            u16 want = 99; if (now > FR(105.6) && now < FR(123.6)) { while (step + 1 < HALO_STEPS && halo_steps[(step + 1) * 2] <= now) step++; want = halo_steps[step * 2 + 1]; } else if (now > FR(166.4)) want = now > FR(172.9) ? 5 : 1;
            if (want != halo) { if (hl > 2) hl -= 2; else hl = 0; if (!hl && queue_empty()) { halo = want; if (want < 6 && want != loaded) { queue(halos[want], T_HALO * 32, 440 * 32); loaded = want; } } } else if (halo < 6 && queue_empty()) { u16 g = 4 + (v >> 2) - (v >> 4); if (hl < g) hl++; else if (hl > g) hl--; }
            u16 hc = now > FR(166) ? RGB(7, 4, 1) : RGB(1, 3, 6); if (now > FR(173)) hc = blend(RGB(7, 4, 1), RGB(7, 7, 5), CLAMP((now - FR(173)) / 12, 0, 16)); halo_light(now / (now > FR(173) ? 2 : 3), hl, hc);
        }
        else
        {
            if (!snow) { snow = TRUE; for (u16 i = 1; i < 16; i++) cram[i] = 0; static u16 m[64]; for (u16 r = 0; r < 22; r++) { for (u16 c = 0; c < 64; c++) m[c] = (T_EXTRA + (rnd() & 15)) | (rnd() & 0x1800); put_map(m, V_PLANE_B, 0, r, 64, 1); } queue_wait(); }
            u16 loop = 0; bool out = FALSE, noise = FALSE; for (u16 i = 0; i < 9; i++) if (cs >= grain[i][0] && cs < grain[i][0] + grain[i][1] * grain[i][2]) loop = 1 + (cs - grain[i][0]) / grain[i][1];
            for (u16 i = 0; i < 4; i++) if (cs >= gap[i][0] && cs < gap[i][0] + gap[i][1]) out = TRUE;
            for (u16 i = 0; i < 7; i++) if (cs >= hiss[i][0] && cs < hiss[i][0] + hiss[i][1]) noise = TRUE;
            fade = out ? 0 : 8;
            u16 a = shake >> 3; if (cs > 920) { a = 6 + (cs - 920) / 26; u16 k = (cs - 920) / 60; line = lfo_line + (k < 11 ? (u16)(40 << k) : (u16)(40 << 11) + k * 777); }     // it goes on where the chip stops: the wave gets finer than a line
            if (loop) lfo_phase = loop * 0x2A00; else lfo_phase += lfo_step;
            wobble(a, line, 0);
            // five channels drift apart, and with them five parts of the picture
            static const s8 drift[6] = { -19, 13, -9, 18, -19, 11 }; u16 l = 0; for (u16 s = 0; s < 6; s++) { s16 d = cs > 300 ? (s32) drift[s] * (s32)(cs - 300) / 700 : 0; if (loop & 1) d = -d; if (loop) d += (s16)(rnd() & 7) - 4; for (u16 e = l + (s & 1 ? 26 : 32); l < e && l < LINES; l++) hscroll[l][0] += d; }
            u16 ill = CLAMP(((s16) cs - 260) / 50, 0, 16); dark = blend(dark, RGB(0, 0, 3), ill); middle = blend(middle, RGB(3, 0, 5), ill); bright = blend(bright, loop & 1 ? RGB(1, 7, 6) : RGB(7, 2, 6), ill); lip = blend(lip, RGB(7, 6, 0), ill); iris = blend(iris, RGB(7, 0, 0), ill);
            string_light((rnd() & 31) | v >> 1, RGB(0, 1, 3), bright); skin(dark, middle, bright, 15, lip, white, iris, cram[17 + (rnd() & 7)]);
            u16 nl = noise ? 16 : cs > 900 ? 5 : 0; cram[1] = scale(RGB(1, 1, 3), nl); cram[2] = scale(RGB(3, 3, 5), nl); cram[3] = scale(RGB(6, 6, 7), nl); { u16 r = rnd(); for (u16 i = 0; i < LINES; i++) { r = r * 25173 + 13849; hscroll[i][1] = r >> 6; } }
            eyes = cs < 40 ? 1 : 2; if (loop) { mouth = (loop * 5 + 1) % 6; aim = (loop & 1) ? 1 : 7; } else aim = 4 + (SIN(now * 2) >> 6); if (loop && cs < 900 && queue_empty() && me.since > 2) { me.pose = aim; show(&full[aim], mouth, 2); }
            if (cs > 940 && queue_empty())                // addresses go wrong
            {
                static u16 wrong[8]; for (u16 i = 0; i < 8; i++) wrong[i] = PAL(2 - (rnd() & 1)) | (rnd() & 0x1800) | (FULL_SLOT0 + (rnd() & 511)); u16 n = 1 + (cs - 940) / 90; while (n--) queue(wrong + (rnd() & 3), V_PLANE_A + ((rnd() % 22) * 64 + rnd() % 38) * 2, 2 + (rnd() & 6));
                aim = me.pose;
            }
            if (cs > 1200) aim = me.pose;
        }
        if (cs < 940) head_tick(CLAMP(aim, 0, 8), mouth, eyes);
        if (now < FR(178)) stars(3);
        NEXT();
    }
    fade = 0; frame();
}

static void voice(u16 from, u16 to, bool rise)           // 3:38, what is left: a face of few lines
{
    clean(); while (now + 5 < from) NEXT(); sky_is(6, 6, 314, 90); lfo_seek(); shake = 0; memset(past, 0, sizeof past);
    head_open(&thin); me.pose = 3; put_map(few_strmap, V_PLANE_A, 0, 0, 40, 22); if (!rise) show(&few[3], 0, 2); sprite_colours(3); queue_wait(); fade = 8; u16 k = 0; s16 aim = 3;
    while (now < to)
    {
        u16 v = AT(lv_voice), eyes = 2; lfo_phase += lfo_step; u16 amp = shake_for(AT(vibrato)); if (shake < (s16) amp * 8) shake++; else if (shake > 0) shake--; wobble(shake >> 3, lfo_line, 0);
        bool up = !rise || k >= RISES; if (!up) { if (frames > 40 + k * 9 && queue_empty()) { show(&rises[k], 0, 0); k++; if (k == RISES) me.since = 0; } }
        else { if (rise && k == RISES) { k++; frames = 0; show(&few[3], 0, 0); } eyes = rise && frames < 50 ? 0 : rise && frames < 60 ? 1 : blink(); aim = 3 + ((SIN(now / 4) + SIN(now / 7 + 40)) * 5 >> 9); if (rise && frames < 90) aim = 3; }
        u16 come = rise ? CLAMP((s16)(now - from) / 10, 2, 16) : 16, lit = 10 + (v >> 3); if (lit > 16) lit = 16;
        string_light(v + (AT(lv_left) >> 2), scale(RGB(1, 1, 3), come), RGB(7, 5, 2)); skin(blend(RGB(1, 1, 2), RGB(2, 0, 1), come), blend(RGB(2, 2, 4), RGB(6, 3, 1), come), blend(RGB(4, 5, 7), RGB(7, 7, 4), come), lit, RGB(7, 3, 2), RGB(7, 7, 7), RGB(1, 4, 7), cram[17]);
        if (up) head_tick(CLAMP(aim, 0, 6), AT(lv_mouth), eyes);
        stars(3); NEXT();
    }
}
