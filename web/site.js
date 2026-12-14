// web/site.js: the one-page site. Plain JS module, no libraries.
// - motion: scroll progress, nav highlight, reveal-on-scroll, count-up numbers, the hero cans
// - Part B: the chat box (POST /ask) with a route trace, the 15-dot scores and the question comparer
// - Part A: the phone preview's product/date switches
// - Part C: the benchmark bars
import { canPicture, CAN } from '/part_a/cans.js';

const $ = id => document.getElementById(id);
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

// Text from the model or the results files: escape first, then allow **bold** only.
function format(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
}
function pill(text, cls = '') { return `<span class="pill ${cls}">${text}</span>`; }
function kbPills(kb) { return kb.map(e => pill(`${e.id} · ${format(e.topic)}`)).join(''); }

// ---------- motion ----------

// Count a number up from 0 once it is on screen. The final text is already in the HTML,
// so without JS (or with reduced motion) the real number shows.
function countUp(node) {
  const end = parseFloat(node.dataset.count), dec = +node.dataset.dec;
  const show = v => { node.textContent = v.toLocaleString('en-IN', { minimumFractionDigits: dec, maximumFractionDigits: dec }); };
  if (reduced) return show(end);
  const start = performance.now(), ms = 1400;
  const step = now => {
    const t = Math.min((now - start) / ms, 1);
    show(end * (1 - Math.pow(1 - t, 3)));        // ease-out
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// Everything marked data-reveal gets .in once it scrolls into view; numbers inside start counting.
const seen = new IntersectionObserver(entries => {
  for (const e of entries) {
    if (!e.isIntersecting) continue;
    e.target.classList.add('in');
    e.target.querySelectorAll('[data-count]').forEach(countUp);
    seen.unobserve(e.target);
  }
}, { threshold: 0.15 });
function watch(root = document) { root.querySelectorAll('[data-reveal]').forEach(n => seen.observe(n)); }

// Progress line at the top, solid nav once scrolled, and the nav link of the section in view.
const sections = ['part-b', 'part-a', 'part-c'].map($);
const navLinks = [...document.querySelectorAll('.links a')];
function onScroll() {
  const max = document.documentElement.scrollHeight - innerHeight;
  $('progress').style.setProperty('--p', max > 0 ? scrollY / max : 0);
  $('nav').classList.toggle('solid', scrollY > 10);
  const current = sections.filter(s => s.getBoundingClientRect().top < innerHeight * 0.4).pop();
  navLinks.forEach(a => a.classList.toggle('on', Boolean(current) && a.hash === '#' + current.id));
}
addEventListener('scroll', onScroll, { passive: true });
onScroll();

// The two cans in the hero: the same photos and printed strips as Part A, from the product files.
async function showCans() {
  const box = $('cans');
  for (const id of ['classic-cold-brew', 'hazelnut-cold-brew']) {
    try {
      const p = await (await fetch(`/part_a/products/${id}.json`)).json();
      const can = document.createElement('div');
      can.className = 'can';
      const tilt = document.createElement('div');
      tilt.className = 'tilt';
      tilt.append(canPicture(p, CAN, p.name));
      can.append(tilt);
      box.append(can);
    } catch { /* no photo is fine: the text of the page still works */ }
  }
  if (reduced) return;
  // a small tilt towards the pointer
  addEventListener('pointermove', e => {
    box.style.setProperty('--tx', (e.clientX / innerWidth - 0.5).toFixed(3));
    box.style.setProperty('--ty', (e.clientY / innerHeight - 0.5).toFixed(3));
  }, { passive: true });
}
showCans();

// ---------- Part B: the saved answers and scores ----------

const rows = JSON.parse($('eval-data').textContent);

// 15 dots per version in the hero: filled = good, hollow = bad; click opens that question below.
function dotsRow(label, cls, key) {
  const dots = rows.map((r, i) => {
    const mark = ['good', 'bad'].includes(r[key].good) ? r[key].good : 'not scored';
    return `<button class="dot ${mark === 'not scored' ? 'none' : mark}" style="--i:${i}" data-n="${r.n}"
      title="Question ${r.n}: ${mark}" aria-label="Question ${r.n}, ${mark}"></button>`;
  }).join('');
  return `<div class="dots-row ${cls}"><span>${label}</span><div class="dots">${dots}</div></div>`;
}
$('kpi-dots').innerHTML = dotsRow('Baseline', 'base', 'baseline') + dotsRow('Mine', 'mine', 'mine');
$('kpi-dots').addEventListener('click', e => {
  const d = e.target.closest('.dot');
  if (!d) return;
  showQuestion(+d.dataset.n);
  $('compare').scrollIntoView({ behavior: reduced ? 'auto' : 'smooth' });
});

// Step 2's picture: 20 tiles, 3 of them picked (just a picture of "3 of 20").
$('kb-art').innerHTML = Array.from({ length: 20 }, (_, i) =>
  `<i class="${[3, 11, 16].includes(i) ? 'pick' : ''}" style="--i:${i}"></i>`).join('');

// ---------- Part B: chat with a route trace ----------

const log = $('chat-log');

function setTrace(step, state, text) {
  const li = $('trace').querySelector(`[data-step="${step}"]`);
  li.className = state;
  li.querySelector('span').textContent = text;
}

function addMessage(who, html, meta = '') {
  const el = document.createElement('div');
  el.className = `msg ${who}`;
  el.innerHTML = `<div class="bubble">${html}</div>${meta ? `<div class="meta">${meta}</div>` : ''}`;
  log.appendChild(el);
  log.scrollTop = log.scrollHeight;
  return el;
}

function metaFor(r) {
  if (r.route === 'skip') return pill('Answered without the LLM', 'free') + pill('₹0');
  return kbPills(r.kb) + pill(`${r.input_tokens} in / ${r.output_tokens} out tokens`) +
    pill(`₹${r.cost_inr.toFixed(4)}`) + pill(`${r.latency_s.toFixed(2)} s`);
}

// After the answer comes back, light the trace to show what really happened.
function showRoute(r) {
  if (r.route === 'skip') {
    setTrace('route', 'done', 'Yes: fixed reply, ₹0');
    setTrace('kb', 'skipped', 'not needed');
    setTrace('model', 'skipped', 'not called');
    return;
  }
  if (!r.route) {                       // the server answered with an error before routing
    ['route', 'kb', 'model'].forEach(s => setTrace(s, '', 'waiting'));
    return;
  }
  const picked = r.kb && r.kb.length;
  setTrace('route', 'done', 'No: ask the model');
  setTrace('kb', picked ? 'done' : '', picked ? r.kb.map(e => e.id).join(', ') : 'no match');
  if (r.answer) setTrace('model', 'done', `${r.input_tokens} in / ${r.output_tokens} out · ${r.latency_s.toFixed(2)} s`);
  else setTrace('model', '', 'no answer');
}

async function askQuestion(question) {
  question = question.trim();
  if (!question) return;
  const button = $('chat-form').querySelector('button');
  button.disabled = true;
  addMessage('user', format(question));
  ['route', 'kb', 'model'].forEach(s => setTrace(s, 'busy', 'working…'));
  const typing = addMessage('bot typing', '<i></i><i></i><i></i>');
  try {
    const res = await fetch('/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                      body: JSON.stringify({ question }) });
    const r = await res.json();
    typing.remove();
    showRoute(r);
    if (r.error) {
      const meta = r.kb ? (r.kb.length ? kbPills(r.kb) : pill('No matching KB entries')) : '';
      addMessage('bot error', format(r.error), meta);
    } else {
      addMessage('bot', format(r.answer), metaFor(r));
    }
  } catch {
    typing.remove();
    ['route', 'kb', 'model'].forEach(s => setTrace(s, '', 'waiting'));
    addMessage('bot error', 'Could not reach the server. Is website.py still running?');
  }
  button.disabled = false;
  $('chat-input').focus({ preventScroll: true });
}

$('chat-form').addEventListener('submit', e => {
  e.preventDefault();
  const input = $('chat-input');
  askQuestion(input.value);
  input.value = '';
});
$('chips').addEventListener('click', e => {
  const b = e.target.closest('button');
  if (b && !$('chat-form').querySelector('button').disabled) askQuestion(b.dataset.q);
});

// ---------- Part B: baseline vs mine ----------

function scoreChip(mark) {
  if (mark !== 'good' && mark !== 'bad') return '<span class="score">Not scored yet</span>';
  return mark === 'good' ? '<span class="score good">Good</span>' : '<span class="score bad">Bad</span>';
}

function showQuestion(n) {
  const r = rows[n - 1];
  document.querySelectorAll('#q-pills button').forEach(b => b.classList.toggle('active', +b.dataset.n === n));
  const mineMeta = r.mine.route === 'skip'
    ? pill('Answered without the LLM', 'free') + pill('₹0')
    : kbPills(r.mine.kb) + pill(`${r.mine.in} in / ${r.mine.out} out`) + pill(`${r.mine.latency.toFixed(2)} s`);
  const detail = $('q-detail');
  detail.innerHTML = `
    <p class="q-question">${n}. ${format(r.question)}</p>
    <p class="q-must"><b>A good answer must:</b> ${format(r.must_have)}</p>
    <div class="q-cols">
      <div class="q-col"><h4>Baseline · big model, whole KB ${scoreChip(r.baseline.good)}</h4>
        <div class="answer">${format(r.baseline.answer)}</div>
        <div class="meta">${pill(`${r.baseline.in} in / ${r.baseline.out} out`)}${pill(`${r.baseline.latency.toFixed(2)} s`)}</div></div>
      <div class="q-col"><h4>Mine ${scoreChip(r.mine.good)}</h4>
        <div class="answer">${format(r.mine.answer)}</div>
        <div class="meta">${mineMeta}</div></div>
    </div>
    ${r.notes ? `<p class="q-notes"><b>My note:</b> ${format(r.notes)}</p>` : ''}`;
  detail.classList.remove('swap');
  void detail.offsetWidth;            // restart the fade for every switch
  detail.classList.add('swap');
}

// One button per question; a red dot where either version was scored bad.
$('q-pills').innerHTML = rows.map(r => {
  const bad = r.baseline.good === 'bad' || r.mine.good === 'bad';
  return `<button data-n="${r.n}" title="${bad ? 'At least one answer scored bad' : 'Both good'}">${r.n}${bad ? '<span class="mark"></span>' : ''}</button>`;
}).join('');
$('q-pills').addEventListener('click', e => {
  const b = e.target.closest('button');
  if (b) showQuestion(+b.dataset.n);
});
showQuestion(1);

// ---------- Part A preview: switch product / pretend it's another date ----------

const frame = $('a-frame');
let aProduct = 'classic-cold-brew';

function loadPreview() {
  const q = new URLSearchParams({ product: aProduct });
  if ($('a-date').value) q.set('today', $('a-date').value);
  frame.src = `/part_a/index.html?${q}`;
  $('a-open').href = frame.src;
  $('a-status').textContent = 'Loading…';
}

function pick(group, button) {
  group.querySelectorAll('button').forEach(b => b.classList.toggle('active', b === button));
}

$('a-products').addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b) return;
  pick($('a-products'), b);
  aProduct = b.dataset.product;
  loadPreview();
});
$('a-dates').addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b) return;
  pick($('a-dates'), b);
  $('a-date').value = b.dataset.date;
  loadPreview();
});
$('a-date').addEventListener('change', () => { pick($('a-dates'), null); loadPreview(); });

// After the frame loads, product.js writes the banner text (or '') on its <body>: show it here.
frame.addEventListener('load', () => {
  let tries = 0;
  const check = () => {
    const body = frame.contentDocument && frame.contentDocument.body;
    if (body && 'offer' in body.dataset) {
      const status = $('a-status');
      status.innerHTML = body.dataset.offer
        ? `Banner <b>shown</b>: “${format(body.dataset.offer)}”`
        : 'Banner <b>hidden</b>: no offer is on for this product on this date.';
      status.classList.remove('flash');
      void status.offsetWidth;
      status.classList.add('flash');
    } else if (++tries < 30) setTimeout(check, 100);
  };
  check();
});

// ---------- Part C: benchmark bars ----------
// Copied from the README's table (python part_c/bench.py, 13 Dec 2026): median ms, 1 lakh orders.
const BENCH = [
  ['Search by phone', 0.25, 22.03],
  ['Search by order ID', 0.22, 16.65],
  ['Search by AWB', 0.20, 34.93],
  ['Suggestions while typing', 0.46, 53.08],
  ['Open tickets of one customer', 0.08, 13.29],
];
const slowest = Math.max(...BENCH.map(b => b[2]));
$('bench-rows').innerHTML = BENCH.map(([name, idx, noidx], i) => `
  <div class="b-row"><span class="b-name">${name}</span>
    <div class="b-line idx" style="--i:${i}"><i style="--w:${idx / slowest}"></i><em>${idx.toFixed(2)} ms</em></div>
    <div class="b-line noidx" style="--i:${i}"><i style="--w:${noidx / slowest}"></i><em>${noidx.toFixed(2)} ms</em></div>
  </div>`).join('');

watch();
