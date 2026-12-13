// part_c/static/app.js: the dashboard's small amount of JavaScript.
// The server builds all HTML; this file switches tabs, runs the live search,
// and handles the buttons on each ticket card.

const results = document.getElementById('results');
const search = document.getElementById('search');

// ---------- tabs ----------
function showTab(name) {
  document.querySelectorAll('.tile').forEach(t => t.classList.toggle('active', t.dataset.tab === name));
  document.querySelectorAll('.panel').forEach(p => p.classList.toggle('active', p.id === name));
}

async function reloadPanel(name) {
  document.getElementById(name).innerHTML = await (await fetch('/panel?view=' + name)).text();
}

// ---------- search: suggestions while typing, full result when one is picked ----------
const suggestBox = document.getElementById('suggest');

async function runSearch(query) {           // show one customer's full profile
  suggestBox.hidden = true;
  results.innerHTML = await (await fetch('/customer?q=' + encodeURIComponent(query))).text();
  results.hidden = false;
}

async function showSuggestions(text) {     // the dropdown under the box
  if (text.length < 2) { suggestBox.hidden = true; return; }
  suggestBox.innerHTML = await (await fetch('/suggest?q=' + encodeURIComponent(text))).text();
  suggestBox.hidden = false;
}

function moveHighlight(step) {             // arrow keys move through the suggestions
  const items = [...suggestBox.querySelectorAll('.sug')];
  if (!items.length) return;
  const now = items.findIndex(i => i.classList.contains('active'));
  const next = (now + step + items.length) % items.length;
  items.forEach((item, i) => item.classList.toggle('active', i === next));
}

let timer;
search.addEventListener('input', () => {   // wait until typing pauses for 150 ms
  clearTimeout(timer);
  timer = setTimeout(() => showSuggestions(search.value.trim()), 150);
});
search.addEventListener('keydown', e => {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); moveHighlight(e.key === 'ArrowDown' ? 1 : -1); }
  if (e.key === 'Escape') suggestBox.hidden = true;
  if (e.key === 'Enter') {                 // Enter = the highlighted suggestion, else the first
    const pick = suggestBox.querySelector('.sug.active') || suggestBox.querySelector('.sug');
    if (pick) pick.click();
  }
});
search.addEventListener('focus', () => { if (suggestBox.innerHTML) suggestBox.hidden = false; });
document.addEventListener('click', e => { if (!e.target.closest('#search-box')) suggestBox.hidden = true; });
document.getElementById('clear').onclick = () => {
  search.value = ''; results.hidden = true; suggestBox.hidden = true; suggestBox.innerHTML = '';
};

// ---------- toast with optional Undo ----------
function toast(text, undo) {
  const t = document.getElementById('toast');
  t.innerHTML = text + (undo ? ' <button>Undo</button>' : '');
  if (undo) t.querySelector('button').onclick = undo;
  t.classList.add('show');
  clearTimeout(t.timer);
  t.timer = setTimeout(() => t.classList.remove('show'), 5000);
}

// ---------- resolve / reopen ----------
async function setStatus(id, to) {
  const res = await fetch(`/status?id=${encodeURIComponent(id)}&to=${to}`, { method: 'POST' });
  const counts = await res.json();
  for (const [key, n] of Object.entries(counts)) document.getElementById('n-' + key).textContent = n;
  // Other cards show "2 open tickets" etc., so redraw every list that depends on tickets.
  await Promise.all(['inbox', 'repeat', 'resolved'].map(reloadPanel));
}

async function reopen(card) {
  const id = card.dataset.id;
  card.classList.add('leaving');
  await new Promise(r => setTimeout(r, 250));
  await setStatus(id, 'open');
  toast(`Ticket ${id} reopened`, async () => { await setStatus(id, 'closed'); toast(`Ticket ${id} resolved`); });
}

async function resolve(card) {
  const id = card.dataset.id;
  card.classList.add('leaving');                     // fade out, then update everything
  await new Promise(r => setTimeout(r, 250));
  await setStatus(id, 'closed');
  toast(`Ticket ${id} resolved`, async () => { await setStatus(id, 'open'); toast(`Ticket ${id} reopened`); });
}

// ---------- one click handler for the whole page ----------
document.addEventListener('click', e => {
  const el = e.target.closest('[data-tab], [data-search], [data-action]');
  if (!el) return;
  e.preventDefault();
  if (el.dataset.tab) return showTab(el.dataset.tab);
  if (el.dataset.search) {                           // a phone / example link: search for it
    search.value = el.dataset.search;
    runSearch(el.dataset.search);
    return window.scrollTo({ top: 0, behavior: 'smooth' });
  }
  if (el.dataset.action === 'reopen') return reopen(el.closest('.resolved'));
  const card = el.closest('.ticket');
  const box = card.querySelector('textarea');
  switch (el.dataset.action) {
    case 'copy':
      return navigator.clipboard.writeText(box.value).then(() => toast('Reply copied ✓'));
    case 'reset':
      box.value = box.dataset.original; return toast('Reply reset to the suggestion');
    case 'whatsapp':  // opens WhatsApp with the edited text; the agent still presses send
      return window.open(`https://wa.me/91${el.dataset.phone}?text=${encodeURIComponent(box.value)}`);
    case 'resolve':
      return resolve(card);
  }
});
