// The two pictures on this page that can be operated. They do what the film's code does, with the film's own data.
(() => {
  const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));

  // Relighting: the tiles are drawn once into a picture of colour numbers. A slider only picks another set of 48 colours.
  for (const fig of document.querySelectorAll('[data-room]')) {
    const room = window.ROOMS?.[fig.dataset.room]; if (!room) continue;
    const tiles = bytes(room.tiles), map = bytes(room.map), pal = bytes(room.pal), numbers = new Uint8Array(320 * 176);
    for (let r = 0; r < 22; r++) for (let c = 0; c < 40; c++) {
      const word = map[(r * 40 + c) * 2] << 8 | map[(r * 40 + c) * 2 + 1], at = ((word & 0x7FF) - 1) * 32, line = word >> 13 & 3;
      for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) {
        const n = tiles[at + y * 4 + (x >> 1)] >> (x & 1 ? 0 : 4) & 15; numbers[(r * 8 + y) * 320 + c * 8 + x] = n ? line * 16 + n : 0;
      }
    }
    const canvas = document.createElement('canvas'), g = canvas.getContext('2d'), image = g.createImageData(320, 176); canvas.width = 320; canvas.height = 176;
    const still = fig.querySelector('img'); canvas.setAttribute('role', 'img'); canvas.setAttribute('aria-label', still.alt); still.replaceWith(canvas);
    const tone = fig.querySelector('[name=tone]'), other = fig.querySelector('[name=light]'), [gx, gy, gw, gh] = room.glass;
    const draw = () => {
      const from = (+other.value * 16 + +tone.value) * 96;
      for (let i = 0; i < numbers.length; i++) {
        const n = numbers[i], hi = pal[from + n * 2], lo = pal[from + n * 2 + 1], o = i * 4;      // ----bbb- ggg-rrr-
        image.data[o] = n ? (lo >> 1 & 7) * 255 / 7 : 0; image.data[o + 1] = n ? (lo >> 5 & 7) * 255 / 7 : 0; image.data[o + 2] = n ? (hi >> 1 & 7) * 255 / 7 : 0; image.data[o + 3] = 255;
      }
      g.putImageData(image, 0, 0); g.fillStyle = '#b6ffff';
      for (let x = 4; x < gw - 4; x += 2) g.fillRect(gx + x, Math.round(gy + gh / 2 - Math.sin(x / gw * Math.PI * 6) * +tone.value * gh / 60), 2, 2);
    };
    for (const e of [tone, other]) e.addEventListener('input', draw); fig.querySelector('.controls').hidden = false; draw();
  }

  // The wobble: every line of the picture is pushed sideways by the chip's vibrato, at the moment the beam gets there.
  for (const fig of document.querySelectorAll('[data-wobble]')) {
    const still = fig.querySelector('img'), canvas = document.createElement('canvas'), g = canvas.getContext('2d'); canvas.width = 320; canvas.height = 176;
    const speed = fig.querySelector('[name=speed]'), depth = fig.querySelector('[name=depth]'), said = fig.querySelector('output'), run = fig.querySelector('button');
    const HZ = [3.98, 5.56, 6.02, 6.37, 6.88, 9.63, 48.1, 72.2, 150, 300, 1200, 5000]; let phase = 0, last = 0, going = false;
    const draw = () => {
      const hz = HZ[speed.value], line = hz / 59.92 / 262; g.fillStyle = '#000'; g.fillRect(0, 0, 320, 176);
      for (let y = 0; y < 176; y++) g.drawImage(still, 0, y, 320, 1, Math.round(depth.value * Math.sin((phase + y * line) * 2 * Math.PI)), y, 320, 1);
      said.textContent = `${hz < 10 ? hz.toFixed(1) : Math.round(hz)} Hz${+speed.value > 7 ? ', faster than the chip can go' : ''}`; speed.setAttribute('aria-valuetext', said.textContent);
    };
    const tick = t => { if (!going) return; phase = (phase + HZ[speed.value] * Math.min(.1, (t - last) / 1000)) % 1; last = t; draw(); requestAnimationFrame(tick); };
    run.addEventListener('click', () => { going = !going; run.textContent = going ? 'Stop' : 'Let it run'; last = performance.now(); if (going) requestAnimationFrame(tick); });
    for (const e of [speed, depth]) e.addEventListener('input', draw);
    const ready = () => { canvas.setAttribute('role', 'img'); canvas.setAttribute('aria-label', still.alt); still.replaceWith(canvas); fig.querySelector('.controls').hidden = false; draw(); };
    still.loading = 'eager'; still.decode().then(ready).catch(() => {});
  }
})();
