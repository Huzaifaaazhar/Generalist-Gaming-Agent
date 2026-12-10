// Shared runtime for the practice suite: canvas, input, menu/terminal states and the score hook.
// Each game calls Suite.run({...}). The harness reads globalThis.__ggaGroundTruthRead() -> {state, value};
// it keeps the best value over the episode, like the competition's own readers.
(function () {
  'use strict';
  const S = {};
  globalThis.Suite = S;

  // ---- seeded RNG (mulberry32); the lockstep clock starts at the same Date every run
  // the harness seeds every page (GGA_SEED, from the evaluation's salt): mix it in, so each seed is a new game
  S.seed = function (game) {
    const h = (typeof globalThis.__ggaSeed === 'number') ? globalThis.__ggaSeed : 0;
    return ((game.seed || 12345) ^ Math.imul(h, 2654435761)) >>> 0;
  };
  S.rng = function (seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };

  S.run = function (game) {
    const W = game.width || 800, H = game.height || 500;
    document.documentElement.style.cssText = 'margin:0;height:100%;background:' + (game.page || '#111');
    document.body.style.cssText = 'margin:0;height:100%;overflow:hidden;display:flex;align-items:center;justify-content:center';
    const canvas = document.createElement('canvas');
    canvas.width = W; canvas.height = H;
    canvas.tabIndex = 0;
    canvas.style.cssText = 'outline:none;max-width:100vw;max-height:100vh;width:100vw;height:100vh;object-fit:contain;image-rendering:auto';
    if (game.fit === 'native') canvas.style.cssText = 'outline:none';
    document.body.appendChild(canvas);
    const ctx = canvas.getContext('2d');

    const st = {
      state: 'menu', score: 0, attempt: 0, t: 0, keys: new Set(), pressed: [], released: [],
      mouse: { x: -1, y: -1, down: false, right: false }, clicks: [], rclicks: [], wheel: 0, typed: [],
      rng: S.rng(S.seed(game)), W, H, ctx, canvas, msg: '',
    };
    S.st = st;

    // ---- score hook
    globalThis.__ggaGroundTruthRead = () => {
      const r = { state: st.state === 'play' ? 'playing' : st.state === 'over' ? 'terminal' : 'menu',
                  value: Number(st.score) || 0 };
      return game.read ? Object.assign(r, game.read(st)) : r;   // e.g. lap times: {value, best_value, best_aggregation:'min'}
    };

    // ---- input (keys by e.key, lower-cased for single characters; codes kept too)
    const keyName = e => (e.key && e.key.length === 1 ? e.key.toLowerCase() : e.key) || e.code;
    addEventListener('keydown', e => {
      const k = keyName(e);
      if (!st.keys.has(k)) st.pressed.push(k);
      st.keys.add(k); if (e.code) st.keys.add(e.code);
      if (e.key && e.key.length === 1) st.typed.push(e.key);
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', ' ', 'Tab'].includes(e.key)) e.preventDefault();
    }, true);
    addEventListener('keyup', e => {
      const k = keyName(e);
      st.keys.delete(k); if (e.code) st.keys.delete(e.code);
      st.released.push(k);
    }, true);
    const toLocal = e => {
      const r = canvas.getBoundingClientRect();
      const s = Math.min(r.width / W, r.height / H);          // object-fit: contain
      const ox = r.left + (r.width - W * s) / 2, oy = r.top + (r.height - H * s) / 2;
      return { x: (e.clientX - ox) / s, y: (e.clientY - oy) / s };
    };
    addEventListener('mousemove', e => { const p = toLocal(e); st.mouse.x = p.x; st.mouse.y = p.y; });
    addEventListener('mousedown', e => {
      const p = toLocal(e); st.mouse.x = p.x; st.mouse.y = p.y;
      if (e.button === 2) { st.mouse.right = true; st.rclicks.push(p); } else { st.mouse.down = true; st.clicks.push(p); }
    });
    addEventListener('mouseup', e => { if (e.button === 2) st.mouse.right = false; else st.mouse.down = false; });
    addEventListener('contextmenu', e => e.preventDefault());
    addEventListener('wheel', e => { st.wheel += e.deltaY; e.preventDefault(); }, { passive: false });

    // ---- helpers for games
    st.key = k => st.keys.has(k);
    st.hit = (p, x, y, w, h) => p.x >= x && p.x <= x + w && p.y >= y && p.y <= y + h;
    st.text = (s, x, y, size, color, align) => {
      ctx.fillStyle = color || '#fff'; ctx.font = (size || 20) + 'px sans-serif';
      ctx.textAlign = align || 'center'; ctx.textBaseline = 'middle'; ctx.fillText(s, x, y);
    };
    st.button = (label, x, y, w, h, color) => {
      ctx.fillStyle = color || '#2d6cdf'; ctx.fillRect(x, y, w, h);
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 2; ctx.strokeRect(x, y, w, h);
      st.text(label, x + w / 2, y + h / 2, Math.min(28, h * 0.5), '#fff');
      return st.clicks.some(p => st.hit(p, x, y, w, h));
    };
    st.start = () => {
      st.state = 'play'; st.score = 0; st.t = 0; st.attempt += 1;
      st.rng = S.rng(S.seed(game) + (game.reseed ? st.attempt * 7919 : 0));
      game.reset && game.reset(st);
    };
    st.over = msg => { st.state = 'over'; st.msg = msg || 'Game over'; st.overAt = st.t; };

    // ---- default menu and game-over screens (a game may draw its own: game.menu / game.overScreen)
    const startKeys = game.startKeys || ['Enter', ' '];
    function defaultMenu() {
      ctx.fillStyle = game.bg || '#16213e'; ctx.fillRect(0, 0, W, H);
      st.text(game.title, W / 2, H * 0.3, Math.round(H * 0.09), '#fff');
      st.text(game.startHint || 'Click START or press Enter', W / 2, H * 0.45, Math.round(H * 0.04), '#ccc');
      if (st.button('START', W / 2 - 90, H * 0.58, 180, 60) ||
          st.pressed.some(k => startKeys.includes(k))) st.start();
    }
    function defaultOver() {
      game.draw(st);
      ctx.fillStyle = 'rgba(0,0,0,0.6)'; ctx.fillRect(0, 0, W, H);
      st.text(st.msg, W / 2, H * 0.35, Math.round(H * 0.07), '#ff6b6b');
      st.text('Score: ' + Math.floor(st.score), W / 2, H * 0.47, Math.round(H * 0.05), '#fff');
      if (st.t - st.overAt > 0.5 && (st.button('AGAIN', W / 2 - 90, H * 0.58, 180, 60) ||
          st.pressed.some(k => (game.restartKeys || ['Enter', ' ', 'r']).includes(k)))) st.start();
    }

    let last = performance.now();
    function frame(now) {
      const dt = Math.min(0.1, Math.max(0, (now - last) / 1000)); last = now;
      st.t += dt;
      try {
        if (st.state === 'menu') (game.menu || defaultMenu)(st, dt);
        else if (st.state === 'play') { game.update(st, dt); if (st.state === 'play') game.draw(st); }
        else (game.overScreen || defaultOver)(st, dt);
        if (game.hud !== false && st.state === 'play') {
          ctx.textAlign = 'left'; ctx.fillStyle = '#fff'; ctx.font = Math.round(H * 0.04) + 'px sans-serif';
          ctx.textBaseline = 'top'; ctx.fillText((game.scoreLabel || 'Score') + ': ' + Math.floor(st.score), 10, 8);
        }
      } catch (err) { console.error(err); }
      st.pressed.length = 0; st.released.length = 0; st.clicks.length = 0; st.rclicks.length = 0;
      st.wheel = 0; st.typed.length = 0;
      requestAnimationFrame(frame);
    }
    if (game.autostart) st.start();
    requestAnimationFrame(frame);
    return st;
  };
})();
