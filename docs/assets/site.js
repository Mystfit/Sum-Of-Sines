// Plates: a picture whose horizontal axis is time, and the sound that belongs to it.
//
//   <figure class="plate two" data-from="88" data-to="128">       seconds at the left and right edge of the picture
//     <div class="pic"><img ...></div>                             "two": left and right channel and a level curve. "one": a single channel
//     <figcaption><div>...</div></figcaption>
//     <audio controls preload="none" src="..." data-start="88" data-length="40" data-sync="name"></audio>
//   </figure>
//
// data-start is the second on the picture's axis at which the sound begins. Plates with the same data-sync hold the same moment of
// two versions: starting one while the other plays carries on from there. Without JavaScript the plain audio controls stay.
(() => {
  const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const el = (tag, cls, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; parent?.append(e); return e; };
  const players = [];

  for (const fig of document.querySelectorAll('.plate')) {
    const from = +fig.dataset.from, to = +fig.dataset.to, pic = fig.querySelector('.pic'), at = s => (s - from) / (to - from) * 100;

    // axes: 40 Hz to 16 kHz, logarithmic
    const rows = fig.classList.contains('two') ? [[0, 330 / 760], [330 / 760, 330 / 760]] : [[0, 1]];
    for (const [top, height] of rows) for (const [f, name] of [[10000, '10 k'], [1000, '1 k'], [100, '100 Hz']]) {
      const t = el('span', 'hz', pic); t.textContent = name; t.style.top = (top + height * (1 - Math.log(f / 40) / Math.log(400))) * 100 + '%';
    }
    if (rows.length > 1) { const t = el('span', 'hz', pic); t.textContent = 'level'; t.style.top = '93%'; }
    const ticks = el('div', 'ticks'); pic.after(ticks);
    const step = [1, 2, 5, 10, 20, 30, 60].find(s => (to - from) / s <= (innerWidth < 700 ? 5 : 10));
    for (let s = Math.ceil(from / step) * step; s <= to + .01; s += step) { const t = el('span', '', ticks); t.textContent = clock(s); t.style.left = at(s) + '%'; }

    const audio = fig.querySelector('audio'); if (!audio) continue;
    const start = +audio.dataset.start, length = +audio.dataset.length, caption = fig.querySelector('figcaption');
    const title = fig.querySelector('strong')?.textContent.replace(/\.$/, '') || 'this clip';
    audio.controls = false; audio.hidden = true; fig.classList.add('sound');

    const run = el('div', 'run' + (length < (to - from) * .95 ? ' part' : ''), pic);
    run.style.left = Math.max(0, at(start)) + '%'; run.style.right = Math.max(0, 100 - at(start + length)) + '%';
    const seek = el('input', '', run); Object.assign(seek, { type: 'range', min: 0, max: length, step: .1, value: 0 }); seek.setAttribute('aria-label', `Position in ${title}`);
    const now = el('div', 'now', pic);
    const button = el('button', 'play'); button.type = 'button';
    button.innerHTML = '<svg class="go" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.5v13l10-6.5z"/></svg><svg class="pause" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 2h3.6v12H3zM9.4 2H13v12H9.4z"/></svg>';
    caption.prepend(button);

    const p = { fig, audio, start, sync: audio.dataset.sync, used: false };
    const name = () => button.setAttribute('aria-label', (audio.paused ? 'Play ' : 'Pause ') + title);
    const draw = () => { const t = audio.currentTime; now.style.left = at(start + t) + '%'; now.classList.toggle('on', p.used); seek.value = t; seek.setAttribute('aria-valuetext', clock(start + t)); p.moved?.(start + t); };
    const frame = () => { draw(); if (!audio.paused) requestAnimationFrame(frame); };
    p.goto = s => {                                              // before the file is there, a position can only be remembered
      p.used = true; const t = Math.min(length - .05, Math.max(0, s - start));
      if (audio.readyState) { audio.currentTime = t; draw(); } else { audio.addEventListener('loadedmetadata', () => { audio.currentTime = t; draw(); }, { once: true }); audio.preload = 'metadata'; audio.load(); }
    };
    p.play = () => {
      const other = players.find(q => q !== p && !q.audio.paused);
      if (other && p.sync && other.sync === p.sync) p.goto(other.start + other.audio.currentTime);
      other?.audio.pause(); p.used = true; audio.play().catch(() => {});
    };
    button.addEventListener('click', () => audio.paused ? p.play() : audio.pause());
    seek.addEventListener('input', () => p.goto(start + +seek.value));
    for (const e of ['play', 'pause', 'ended']) audio.addEventListener(e, () => { button.classList.toggle('playing', !audio.paused); name(); frame(); });
    name(); players.push(p);

    const parts = fig.querySelectorAll('.parts button');
    parts.forEach(b => b.addEventListener('click', () => { p.goto(+b.dataset.at); p.play(); }));
    if (parts.length) p.moved = s => { let here; parts.forEach(b => { b.classList.remove('here'); if (+b.dataset.at <= s + .05) here = b; }); if (p.used) here?.classList.add('here'); };
  }
})();
