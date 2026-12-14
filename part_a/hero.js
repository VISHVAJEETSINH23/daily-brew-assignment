// part_a/hero.js: the full-screen slider above the product, one slide per product (built from the
// product JSON files). On a slide change the old slide streaks out and the new one streaks in
// (motion-blur copies) and a short clip plays; "Shop Now" flies the can into the cart. The page still
// scrolls: the wheel and up/down swipes scroll, only left/right swipes, arrows, dashes and keys change
// slides. product.js calls startHero(products), the page's own product first.
import { photoURL, clipURL, printStrips } from './cans.js';
import { addItem, readCart, countItems } from './cart.js';

export function startHero(products) {
const pageProduct = products[0].id;
const params = new URLSearchParams(location.search);
const SLIDES = products.map(p => ({
  name: p.name, product: p.id, pill: p.badge, head: [p.short_name, 'Cold Brew'], body: p.hero_lines, alt: p.can.alt,
  plate: p.can.photo, pre: p.can.still, clip: p.can.clip, vy: p.can.clip_y, vs: p.can.clip_scale, json: p,
  c: { stage: p.theme.stage, ink: p.theme.ink, muted: p.theme.muted, pill: p.theme.accent, fill: p.theme.accent,
       fillInk: p.theme.accent_ink, line: p.theme.accent, lineInk: '#ffffff', navInk: '#ffffff',
       canInk: p.can.ink, canEdge: p.can.ink_edge } }));

const hero = document.getElementById('hero');
const cart = document.getElementById('cart');
const dashBox = document.getElementById('dashes');
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

// ---------- build the slides ----------
const S = SLIDES.map((d, i) => {
  const el = document.createElement('section');
  el.className = 'slide' + (i === 0 ? ' is-on' : '');
  el.setAttribute('aria-roledescription', 'slide');
  el.setAttribute('aria-label', `${i + 1} of ${SLIDES.length}: ${d.name}`);
  const plateURL = photoURL(d.plate, 2048);
  for (const [k, v] of Object.entries(d.c)) el.style.setProperty('--' + k, v);
  el.style.setProperty('--img', `url("${plateURL}")`);
  const H = 'h2';                       // the product below has the page's h1
  el.innerHTML = `
    <div class="art"><div class="mv">
      <img alt="" decoding="async">
      <i class="mir l"></i><i class="mir r"></i>
      <div class="vid" style="--vy:${d.vy};--vs:${d.vs}">
        <img class="pre" alt="" decoding="async">
        <video muted playsinline disablepictureinpicture crossorigin="anonymous" preload="${i === 0 ? 'auto' : 'metadata'}"></video>
      </div>
      <i class="seam"></i>
    </div></div>
    <div class="copy">
      <span class="pill"></span>
      <${H}><span></span><span></span></${H}>
      <p class="body"><span></span> <span></span></p>
      <div class="btns"><a class="btn fill" href="#" data-shop>Shop Now</a><a class="btn line" href="#" data-learn>Learn More</a></div>
    </div>`;
  const prints = printStrips(d.json);
  el.querySelector('.seam').before(...prints);
  const img = el.querySelector('.mv > img');
  img.src = plateURL; img.alt = d.alt;
  el.querySelector('.pre').src = photoURL(d.pre, 1920);
  const video = el.querySelector('video');
  video.muted = true;  // the property, not just the attribute, is what lets muted autoplay start
  video.src = clipURL(d.clip);
  el.querySelector('.pill').textContent = d.pill;
  el.querySelectorAll(`${H} span`).forEach((s, j) => { s.textContent = d.head[j]; });
  el.querySelectorAll('.body span').forEach((s, j) => { s.textContent = d.body[j]; });
  hero.insertBefore(el, document.getElementById('prev'));

  const dash = document.createElement('button');
  dash.setAttribute('role', 'tab');
  dash.setAttribute('aria-label', d.name);
  dash.addEventListener('click', () => { if (i !== cur) go(i, i < cur ? -1 : 1); arm(); });
  dashBox.append(dash);

  return { el, img, art: el.querySelector('.art'), mv: el.querySelector('.mv'), copy: el.querySelector('.copy'),
           vid: el.querySelector('.vid'), pre: el.querySelector('.pre'), video, seam: el.querySelector('.seam'),
           prints,
           mirs: [...el.querySelectorAll('.mir')], data: d, dash };
});

let cur = 0;
let U = 1;  // current --u, kept in JS too so the engine needs no layout reads

// ---------- layout: the 1440x900 design frame ----------
function fit() {
  // fill the first screen below the offer banner (the banner can appear after load)
  hero.style.height = Math.max(480, innerHeight - hero.offsetTop) + 'px';
  const W = hero.clientWidth, H = hero.clientHeight;
  const small = W <= 820 || H > W;
  hero.classList.toggle('sm', small);
  let u, ox, oy, nu;
  if (!small) {
    const contain = Math.min(W / 1440, H / 900), cover = Math.max(W / 1440, H / 900);
    nu = Math.min(W / 1440, Math.max(H / 900, .8));
    u = Math.min(cover, contain * 1.12, (H - 68 * nu) / 790);   // product never slides under the nav
    ox = (W - 1440 * u) / 2;
    oy = Math.min((H - 900 * u) / 2, H - 870 * u);              // keep the dashes in view
  } else {
    const copyH = Math.max(240, ...S.map(s => s.copy.offsetHeight));
    const navH = 64, dashH = 64;
    u = Math.max(.15, Math.min(W / 600, (H - navH - dashH - copyH - 8) / 425));
    ox = W / 2 - 728 * u;                                       // product centre of the frame
    oy = navH + Math.max(0, (H - navH - dashH - (425 * u + copyH)) / 2) - 80 * u;
    nu = Math.max(.62, Math.min(W / 760, 1));
  }
  U = u;
  hero.style.setProperty('--u', u);
  hero.style.setProperty('--ox', ox + 'px');
  hero.style.setProperty('--oy', oy + 'px');
  hero.style.setProperty('--nu', nu);
  hero.classList.toggle('gx', ox > .5);
  hero.classList.toggle('gy', oy > .5);
}

function setUI(i) {
  hero.style.setProperty('--navInk', SLIDES[i].c.navInk);
  S.forEach((s, j) => {
    s.dash.classList.toggle('active', j === i);
    s.dash.setAttribute('aria-selected', j === i);
  });
}

// ---------- entrance clips ----------
function startClip(s) {
  if (reduced) return;
  const v = s.video;
  s.vid.classList.add('on');            // the before still shows at once
  v.classList.remove('on');
  v.pause();
  try { v.currentTime = 0; } catch (e) {}
  v.defaultPlaybackRate = v.playbackRate = 1.5;   // 5.2 s clip -> 3.47 s
  const show = () => v.classList.add('on');       // video covers the identical still on its first frame
  if ('requestVideoFrameCallback' in v) v.requestVideoFrameCallback(show);
  else v.addEventListener('playing', show, { once: true });
  v.play().catch(() => {});
}

function stopClip(s) {
  s.video.pause();
  s.vid.classList.remove('on');         // the plate underneath matches the last frame
  s.video.classList.remove('on');
}

// ---------- slide switch engine ----------
const K = 2302, P = 2.4, OLD_COPY = 1.13, A = 214, T0 = .533, TAU = .197, CAP = 900, IN_ART = .47,
      F0 = .18, F1 = .82, END = 1.7, V0 = 750, KS = .07;
const smooth = x => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
let anim = null;

function snapshot(s) {
  // 960x540 frame of what the clip box shows now, for the plate ghosts
  const c = document.createElement('canvas');
  c.width = 960; c.height = 540;
  const g = c.getContext('2d');
  try {
    if (s.video.classList.contains('on') && s.video.readyState >= 2) g.drawImage(s.video, 0, 0, 960, 540);
    else if (s.pre.naturalWidth) g.drawImage(s.pre, 0, 0, s.pre.naturalWidth, s.pre.naturalWidth * 9 / 16, 0, 0, 960, 540);
  } catch (e) {}
  return c;
}

function makeGhosts(s) {
  const plates = [], texts = [];
  const clipOn = s.vid.classList.contains('on');
  const snap = clipOn ? snapshot(s) : null;
  for (let k = 0; k < 3; k++) {
    const m = s.mv.cloneNode(false);
    m.classList.add('ghost');
    m.append(s.img.cloneNode(), ...s.mirs.map(x => x.cloneNode()));
    if (snap) {
      const v = s.vid.cloneNode(false);
      v.classList.add('on');
      const c = document.createElement('canvas');
      c.width = 960; c.height = 540;
      c.getContext('2d').drawImage(snap, 0, 0);
      v.append(c);
      m.append(v);
    }
    m.append(...s.prints.map(p => p.cloneNode(true)), s.seam.cloneNode());
    m.style.opacity = .001;              // drawn now, so the GPU has them before anything moves
    s.art.append(m);
    plates.push(m);
  }
  for (let k = 0; k < 9; k++) {
    const c = s.copy.cloneNode(true);
    c.classList.add('ghost');
    c.inert = true;
    c.setAttribute('aria-hidden', 'true');
    c.querySelectorAll('img').forEach(i => { i.alt = ''; });
    c.style.opacity = .001;
    s.el.append(c);
    texts.push(c);
  }
  return { plates, texts };
}

// Main layer + copies spread over the streak length L; main leads in the direction of travel.
function spread(main, copies, x, speed, isText, lead) {
  const Ld = Math.min(220, Math.max(0, (speed - V0) * KS));   // design px
  const tf = `translate3d(${x}px,0,0)`;
  if (Ld < 1.5) {
    main.style.transform = tf;
    for (const c of copies) { c.style.transform = tf; c.style.opacity = .001; }
    return;
  }
  const L = Ld * U, n = copies.length + 1;
  const w = 1 - .75 * Math.min(1, Ld / 20);
  [main, ...copies].forEach((el, j) => {
    el.style.transform = `translate3d(${x + (j / (n - 1) - .5) * L * lead}px,0,0)`;
    if (j > 0) el.style.opacity = isText ? w : 1 / (j + 1);   // plates: 1, 1/2, 1/3, 1/4 = an exact average
  });
}

function apply(a, t) {
  const d = a.d;
  const f = smooth((t - F0) / (F1 - F0));
  a.inc.el.style.opacity = Math.max(f, .001);
  if (f >= .5 && !a.uiDone) { setUI(a.to); a.uiDone = true; }

  // incoming: flies in from the side of travel, settles exponentially
  let ix = A * Math.exp(-(t - T0) / TAU), vIn;
  if (ix > CAP) { ix = CAP; vIn = 0; } else vIn = ix / TAU;
  a.lastIx = ix;
  spread(a.inc.mv, a.gIn.plates, d * ix * IN_ART * U, vIn * IN_ART, false, d);
  spread(a.inc.copy, a.gIn.texts, d * ix * U, vIn, true, d);

  // outgoing: accelerates out the other way, until the stage has dissolved
  if (f < 1) {
    const p = K * Math.pow(t, P), v = K * P * Math.pow(t, P - 1);
    spread(a.out.mv, a.gOut.plates, (d * -p + a.carry * IN_ART) * U, v, false, d);
    spread(a.out.copy, a.gOut.texts, (d * -p * OLD_COPY + a.carry) * U, v * OLD_COPY, true, d);
  } else if (!a.outHidden) {
    a.out.el.style.visibility = 'hidden';
    a.outHidden = true;
  }
}

function clearSlide(s) {
  s.mv.style.transform = s.copy.style.transform = '';
  s.el.style.opacity = s.el.style.visibility = '';
}

function finish(a) {
  cancelAnimationFrame(a.raf);
  for (const g of [a.gIn, a.gOut]) [...g.plates, ...g.texts].forEach(n => n.remove());
  clearSlide(a.inc); clearSlide(a.out);
  stopClip(a.out);
  a.out.el.classList.remove('is-on', 'is-in');
  a.inc.el.classList.remove('is-in');
  a.inc.el.classList.add('is-on');
  if (!a.uiDone) setUI(a.to);
  anim = null;
}

function go(to, d) {
  if (to === cur && !anim) return;
  if (reduced) {                       // instant swap: no streak, no dissolve
    if (anim) finish(anim);
    S[cur].el.classList.remove('is-on');
    S[to].el.classList.add('is-on');
    cur = to; setUI(to);
    return;
  }
  let carry = 0;
  if (anim) {                          // interrupt: start from where the slide is now
    carry = anim.d * anim.lastIx;
    finish(anim);
  }
  const out = S[cur], inc = S[to];
  S.forEach((s, i) => { if (i !== cur && i !== to) { s.el.classList.remove('is-on', 'is-in'); stopClip(s); } });
  out.el.classList.add('is-on');
  out.el.style.visibility = '';
  inc.el.classList.remove('is-on');
  inc.el.classList.add('is-in');
  inc.el.style.visibility = '';
  inc.el.style.opacity = .001;
  startClip(inc);
  const a = { out, inc, to, d, carry, t0: performance.now(), lastIx: CAP, uiDone: false, outHidden: false,
              gOut: makeGhosts(out), gIn: makeGhosts(inc) };
  anim = a;
  cur = to;
  apply(a, 0);                          // same frame, so nothing snaps
  const tick = now => {
    if (anim !== a) return;
    const t = (now - a.t0) / 1000;
    if (t >= END) { finish(a); return; }
    apply(a, t);
    a.raf = requestAnimationFrame(tick);
  };
  a.raf = requestAnimationFrame(tick);
}

// ---------- autoplay ----------
let timer = 0, onScreen = true;
function arm() {
  clearTimeout(timer);
  if (reduced || document.hidden || !onScreen) return;
  timer = setTimeout(() => { go((cur + 1) % S.length, 1); arm(); }, 4500);
}

// ---------- steps: wheel, touch, keys (no wrap, one at a time) ----------
let lastStep = -1e9, queued = null, qTimer = 0;
function doStep(dir) {
  const n = cur + dir;
  if (n < 0 || n >= S.length) return;
  lastStep = performance.now();
  go(n, dir);
  arm();
}
function requestStep(dir) {
  const now = performance.now();
  if (now - lastStep >= 1100) { doStep(dir); return; }
  queued = { dir, at: now };            // one deep
  clearTimeout(qTimer);
  qTimer = setTimeout(() => {
    if (queued && performance.now() - queued.at < 1600) doStep(queued.dir);
    queued = null;
  }, lastStep + 1100 - now);
}


let tx = 0, ty = 0;
hero.addEventListener('touchstart', e => { tx = e.touches[0].clientX; ty = e.touches[0].clientY; }, { passive: true });
hero.addEventListener('touchend', e => {
  const t = e.changedTouches[0], dx = t.clientX - tx, dy = t.clientY - ty;
  if (Math.max(Math.abs(dx), Math.abs(dy)) <= 40) return;
  if (Math.abs(dx) > Math.abs(dy)) requestStep(dx < 0 ? 1 : -1);   // left = next; up/down just scrolls
});

document.addEventListener('keydown', e => {
  if (!onScreen || e.altKey || e.ctrlKey || e.metaKey) return;   // up/down/space keep scrolling the page
  if (e.key === 'ArrowRight') { e.preventDefault(); requestStep(1); }
  else if (e.key === 'ArrowLeft') { e.preventDefault(); requestStep(-1); }
});

document.getElementById('prev').addEventListener('click', () => { go((cur + S.length - 1) % S.length, -1); arm(); });
document.getElementById('next').addEventListener('click', () => { go((cur + 1) % S.length, 1); arm(); });

// ---------- Shop Now: the can flies into the cart ----------
const easeInOutCubic = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;

// The badge on the Cart button shows how many cans are in cart.js; it bounces when that changes.
function showCount(count, animate) {
  let badge = cart.querySelector('.badge');
  if (count === 0) { if (badge) badge.remove(); cart.setAttribute('aria-label', 'Cart'); return; }
  const first = !badge;
  if (!badge) { badge = document.createElement('span'); badge.className = 'badge'; cart.append(badge); }
  badge.textContent = count;
  cart.setAttribute('aria-label', `Cart, ${count} item${count === 1 ? '' : 's'}`);
  if (reduced || !animate) return;
  cart.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.14,.84)', offset: .28 },
                { transform: 'scale(.95,1.08)', offset: .58 }, { transform: 'scale(1.02,.98)', offset: .8 },
                { transform: 'scale(1)' }], { duration: 560, easing: 'ease-out' });
  badge.animate([{ transform: `scale(${first ? 0 : 1})` }, { transform: 'scale(1.35)', offset: .45 }, { transform: 'scale(1)' }],
                { duration: 420, easing: 'cubic-bezier(.2,.7,.3,1)', fill: 'forwards' });
}

showCount(countItems(readCart()), false);
document.addEventListener('cart:change', e => showCount(e.detail.count, true));

function flyToCart(s) {
  const addOne = () => addItem(s.data.product, 1);
  if (reduced) { addOne(); return; }
  const r = s.img.getBoundingClientRect();
  const k = r.width / 2048;
  const w = 224 * k, h = 564 * k;
  const sx = r.left + (806 + 112) * k, sy = r.top + (134 + 282) * k;     // centre of the can in the plate
  const c = cart.getBoundingClientRect();
  const ex = c.left + c.width / 2, ey = c.top + .55 * c.height;
  const cx = sx + .8 * (ex - sx), cy = Math.max(6, ey - 80);
  const end = .95 * c.height / h, side = ex >= sx ? 1 : -1;
  const fly = document.createElement('div');
  fly.className = 'fly';
  Object.assign(fly.style, { width: w + 'px', height: h + 'px', left: sx - w / 2 + 'px', top: sy - h / 2 + 'px' });
  const box = document.createElement('div');
  box.className = 'plate-box';
  Object.assign(box.style, { width: r.width + 'px', height: r.width * 1280 / 2048 + 'px', left: -806 * k + 'px', top: -134 * k + 'px' });
  box.style.setProperty('--pw', r.width + 'px');
  box.style.setProperty('--img', `url("${s.img.currentSrc || s.img.src}")`);
  box.style.setProperty('--canInk', s.data.c.canInk);
  box.style.setProperty('--canEdge', s.data.c.canEdge);
  box.append(...s.prints.map(p => p.cloneNode(true)));
  fly.append(box);
  document.body.append(fly);
  const t0 = performance.now();
  const step = now => {
    const p = Math.min(1, (now - t0) / 1050), t = easeInOutCubic(p);
    const x = (1 - t) ** 2 * sx + 2 * (1 - t) * t * cx + t * t * ex;
    const y = (1 - t) ** 2 * sy + 2 * (1 - t) * t * cy + t * t * ey;
    const lift = p < .14 ? 1 + .06 * Math.sin(p / .14 * Math.PI / 2) : 1.06;
    const sc = lift * (1 + (end - 1) * Math.pow(t, .6));
    fly.style.transform = `translate3d(${x - sx}px,${y - sy}px,0) rotate(${side * 14 * Math.sin(Math.PI * t)}deg) scale(${sc})`;
    fly.style.opacity = p > .9 ? (1 - p) / .1 : 1;
    if (p < 1) requestAnimationFrame(step);
    else { fly.remove(); addOne(); }
  };
  requestAnimationFrame(step);
}

hero.addEventListener('click', e => {
  const shop = e.target.closest('[data-shop]');
  if (shop) {
    e.preventDefault();
    const s = S.find(x => x.copy === shop.closest('.copy'));
    if (s) flyToCart(s);
    arm();
    return;
  }
  const learn = e.target.closest('[data-learn]');
  const s = learn && S.find(x => x.copy === learn.closest('.copy'));
  if (s && s.data.product !== pageProduct) {          // the other product: open its page
    e.preventDefault();
    params.set('product', s.data.product);
    location.href = `?${params}#product`;             // and land on its details, below the slider
    return;
  }
  if (learn || e.target.closest('[data-to-product]')) {
    e.preventDefault();
    document.getElementById('product').scrollIntoView({ behavior: reduced ? 'auto' : 'smooth' });
    return;
  }
  if (e.target.closest('.links a, .search, .cart')) e.preventDefault();   // demo links (Cart opens the drawer)
});

// ---------- tab hidden or slider scrolled away: pause the clip and the autoplay ----------
function pauseOrResume() {
  const v = S[cur].video;
  if (document.hidden || !onScreen) { clearTimeout(timer); v.pause(); }
  else {
    if (!reduced && S[cur].vid.classList.contains('on') && !v.ended && v.currentTime > 0) v.play().catch(() => {});
    arm();
  }
}
document.addEventListener('visibilitychange', pauseOrResume);
new IntersectionObserver(([en]) => { onScreen = en.isIntersecting; pauseOrResume(); }, { threshold: .25 }).observe(hero);

// ---------- start ----------
fit();
setUI(0);
addEventListener('resize', fit);
new ResizeObserver(fit).observe(document.getElementById('offer'));
if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);

// Warm the other two decoders one at a time, so the first switch to them doesn't stall.
async function warm() {
  for (const s of S.slice(1)) {
    const v = s.video;
    try {
      await v.play();
      await new Promise(r => setTimeout(r, 120));
      if (S[cur] === s) continue;        // the user already switched to it: leave its clip playing
      v.pause();
      v.currentTime = 0;
    } catch (e) {}
  }
}

Promise.all(S.map(s => s.img.decode().catch(() => {}))).then(() => {
  if (reduced) return;
  S[0].video.addEventListener('playing', warm, { once: true });
  startClip(S[0]);
  arm();
});
}
