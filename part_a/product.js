// part_a/product.js: builds the whole page from products/<id>.json (plus the related products)
// and offers.json: the slider on top (hero.js), then the product sections. Every piece of text goes
// in with textContent, so nothing in the JSON can inject HTML.
import { offerFor, nowFrom, discountPercent, ratingSummary, formatPrice, endLabel } from './offer.js';
import { canPicture, SCENE, CAN } from './cans.js';
import { startHero } from './hero.js';
import { revealOnScroll, flyTo, bump } from './motion.js';
import { el, getJSON } from './dom.js';
import { addItem, readCart, countItems } from './cart.js';
import { makeCartDrawer } from './cart-drawer.js';

const params = new URLSearchParams(location.search);
const askedFor = params.get('product') || 'classic-cold-brew';
const productId = /^[a-z0-9-]+$/.test(askedFor) ? askedFor : 'not-a-valid-id';
const now = nowFrom(params.get('today'), new Date());

// Link to another product, keeping ?today= so a banner test carries over.
function productUrl(id) {
  const next = new URLSearchParams(params);
  next.set('product', id);
  return `?${next}`;
}

// The checkout page, also keeping ?today= (the offers depend on the date).
const checkoutUrl = params.get('today') ? `checkout.html?today=${encodeURIComponent(params.get('today'))}` : 'checkout.html';

// Five dim stars with a gold copy on top, cut to the rating.
function stars(rating) {
  return el('span', { class: 'stars', role: 'img', 'aria-label': `${rating} out of 5 stars`, style: `--pct:${rating / 5 * 100}%` },
    '★★★★★', el('span', { class: 'fill', 'aria-hidden': 'true', text: '★★★★★' }));
}

// A page section with a plain heading; it fades in when it scrolls into view.
function section(id, heading, ...body) {
  return el('section', { class: 'block', id, 'data-reveal': '' },
    el('div', { class: 'wrap' }, el('h2', { text: heading }), ...body));
}

// The page's colours come from the product's JSON theme.
function applyTheme(theme) {
  const root = document.documentElement.style;
  for (const [key, value] of Object.entries(theme)) root.setProperty('--' + key.replace('_', '-'), value);
}

// ---------- offer banner ----------

function showOffer(offers, product) {
  const offer = offerFor(offers, product.id, now);
  const box = document.getElementById('offer');
  document.body.dataset.offer = offer ? offer.text : '';  // lets the one-page site say what happened
  if (!offer) { box.hidden = true; return; }  // outside its dates (or none for this product): no banner
  const parts = [
    el('span', { text: offer.text }),
    offer.code && el('button', { class: 'code', type: 'button', 'data-code': offer.code, title: 'Copy code',
                                 text: `Code ${offer.code}` }),
    el('span', { class: 'ends', text: `Ends ${endLabel(offer)}` })];
  box.replaceChildren(...parts.filter(Boolean));  // an offer without a code must not print "null"
  box.hidden = false;
}

// ---------- sections ----------

function buySection(p, rating) {
  const off = discountPercent(p.price, p.mrp);
  const photo = el('div', { class: 'photo' },
    canPicture(p, SCENE, p.can.alt),
    p.badge && el('span', { class: 'tag', text: p.badge }));
  const qtyText = el('span', { class: 'qty-n', text: '1' });

  const box = el('div', { class: 'buybox' },
    el('h1', {}, el('span', { class: 'brandline', text: 'Daily Brew' }), ' ',
      el('span', { text: p.name.replace(/^Daily Brew\s*/, '') })),
    el('p', { class: 'size', text: p.size }),
    rating.count > 0 && el('a', { class: 'rating-link', href: '#reviews' },
      stars(rating.average), el('span', { text: `${rating.average} · ${rating.count} reviews` })),
    el('p', { class: 'tagline', text: p.tagline }),
    el('div', { class: 'price-row' },
      el('span', { class: 'price', text: formatPrice(p.price) }),
      off > 0 && el('s', { class: 'mrp', text: `MRP ${formatPrice(p.mrp)}` }),
      off > 0 && el('span', { class: 'off', text: `${off}% off` })),
    el('p', { class: 'per-unit', text: `${formatPrice(Math.round(p.price / p.units))} per ${p.unit_name} · inclusive of all taxes` }),
    el('ul', { class: 'highlights' }, p.highlights.map(h => el('li', { text: h }))),
    el('div', { class: 'cart-row' },
      el('div', { class: 'qty' },
        el('button', { type: 'button', 'aria-label': 'One less', 'data-qty': '-1', text: '−' }), qtyText,
        el('button', { type: 'button', 'aria-label': 'One more', 'data-qty': '1', text: '+' })),
      el('button', { class: 'add', type: 'button', 'data-add': '', text: 'Add to cart' })),
    el('p', { class: 'ship', text: p.shipping_note }));

  return { node: el('section', { class: 'buy' }, el('div', { class: 'wrap' }, photo, box)), photo, qtyText };
}

function benefitsSection(p) {
  return section('benefits', 'Why you’ll love it',
    el('div', { class: 'benefits' }, p.benefits.map((b, i) =>
      el('div', { class: 'benefit' },
        el('span', { class: 'num', text: String(i + 1).padStart(2, '0') }),
        el('h3', { text: b.title }), el('p', { text: b.text })))));
}

function insideSection(p) {
  return el('section', { class: 'block', id: 'inside', 'data-reveal': '' }, el('div', { class: 'wrap split' },
    el('div', { id: 'ingredients' },
      el('h2', { text: 'Ingredients' }),
      el('ul', { class: 'ticks' }, p.ingredients.items.map(item => el('li', { text: item }))),
      el('p', { class: 'note', text: p.ingredients.note })),
    el('div', { id: 'serve' },
      el('h2', { text: 'How to serve' }),
      el('ol', { class: 'steps' }, p.how_to_serve.map(step => el('li', { text: step }))))));
}

function faqSection(p) {
  return section('faqs', 'FAQs',
    el('div', { class: 'faqs' }, p.faqs.map((f, i) =>
      el('details', i === 0 ? { open: '' } : {},
        el('summary', {}, el('span', { text: f.q }), el('span', { class: 'pm', 'aria-hidden': 'true' })),
        el('p', { text: f.a })))));
}

function reviewsSection(p, rating) {
  const date = d => new Date(d).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
  return section('reviews', 'Customer reviews',
    el('div', { class: 'review-summary' },
      el('span', { class: 'big', text: rating.average.toFixed(1) }),
      el('div', {}, stars(rating.average), el('p', { class: 'muted', text: `Based on ${rating.count} reviews` }))),
    el('div', { class: 'reviews' }, p.reviews.map(r =>
      el('article', { class: 'review' },
        stars(r.rating),
        el('h3', { text: r.title }),
        el('p', { text: r.text }),
        el('p', { class: 'who', text: `${r.name}, ${r.city} · ${date(r.date)}` })))));
}

function relatedSection(related) {
  return section('related', 'You may also like', related.map(r => {
    const t = r.theme;
    return el('a', { class: 'related', href: productUrl(r.id),
                     style: `--r-stage:${t.stage};--r-ink:${t.ink};--r-muted:${t.muted};--r-accent:${t.accent}` },
      el('div', { class: 'pic' }, canPicture(r, CAN)),
      el('div', { class: 'info' },
        el('span', { class: 'name', text: r.name }),
        el('span', { class: 'line', text: `${formatPrice(r.price)} · ${r.size}` }),
        el('span', { class: 'go', text: 'View product →' })));
  }));
}

// ---------- cart: the fly-in animation, the buy bar and the count ----------

function cartIcon() {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', 'M5 8h14l-1.3 12.5H6.3L5 8zm4 2.5V7a3 3 0 0 1 6 0v3.5');
  svg.append(path);
  return svg;
}

function buyBar(p) {
  const count = el('span', { class: 'count' });
  const bag = el('button', { class: 'bag', type: 'button', 'data-open-cart': '' }, cartIcon(), count);
  const showCount = total => {
    count.textContent = total;
    count.hidden = total === 0;
    bag.setAttribute('aria-label', `Open cart, ${total} item${total === 1 ? '' : 's'}`);
  };
  showCount(countItems(readCart()));
  const bar = el('div', { class: 'buybar' },
    el('div', { class: 'thumb' }, canPicture(p, CAN)),
    el('div', { class: 'meta' }, el('b', { text: p.name.replace(/^Daily Brew\s*/, '') }), el('span', { text: `${formatPrice(p.price)} · ${p.size}` })),
    el('button', { class: 'add', type: 'button', 'data-add': '', text: 'Add to cart' }),
    bag);
  document.addEventListener('cart:change', e => { showCount(e.detail.count); bump(bag); });
  return { bar, bag };
}

// Shows the buy bar once the main "Add to cart" has scrolled up out of view.
function showBarAfter(row, bar) {
  new IntersectionObserver(([e]) => {
    bar.classList.toggle('show', !e.isIntersecting && e.boundingClientRect.top < 0);
  }).observe(row);
}

// Where the can sits inside the scene picture, so the flying copy starts exactly on top of it.
function canRect(scenePic) {
  const r = scenePic.getBoundingClientRect(), k = r.width / SCENE[2];
  return new DOMRect(r.left + (CAN[0] - SCENE[0]) * k, r.top + (CAN[1] - SCENE[1]) * k, CAN[2] * k, CAN[3] * k);
}

// ---------- the page ----------

function renderProduct(p, related) {
  const rating = ratingSummary(p.reviews);
  document.title = `${p.name}, ${p.size} · Daily Brew`;
  applyTheme(p.theme);

  const buy = buySection(p, rating);
  const { bar, bag } = buyBar(p);
  let qty = 1;

  const drawer = makeCartDrawer(checkoutUrl);
  document.getElementById('cart').addEventListener('click', drawer.open);   // the slider's Cart button

  function addToCart(n, fromBar) {
    toast(`Added ${n} × ${p.short_name} to your cart`);
    const landed = () => addItem(p.id, n);
    if (fromBar) { landed(); return; }                // the bar is the cart: nothing to fly
    bar.classList.add('show', 'peek');                 // the bar comes up to catch the can
    clearTimeout(bar.peekTimer);
    bar.peekTimer = setTimeout(() => bar.classList.remove('peek'), 2600);
    const from = canRect(buy.photo.querySelector('.can-pic'));
    flyTo(canPicture(p, CAN), from, bag, landed);
  }

  document.getElementById('product').addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    if ('openCart' in b.dataset) { drawer.open(); return; }
    if (b.dataset.qty) { qty = Math.min(10, Math.max(1, qty + Number(b.dataset.qty))); buy.qtyText.textContent = qty; }
    if ('add' in b.dataset) addToCart(b.closest('.buybar') ? 1 : qty, Boolean(b.closest('.buybar')));
  });

  const page = [
    buy.node,
    benefitsSection(p),
    insideSection(p),
    faqSection(p),
    reviewsSection(p, rating),
    related.length > 0 && relatedSection(related),
    el('footer', { class: 'foot' },
      el('span', { class: 'mark', text: 'Daily Brew' }),
      el('p', { text: 'Demo store for a take-home assignment. Orders are not sent anywhere and no payment is taken.' })),
    bar,
  ];
  const main = document.getElementById('product');
  main.replaceChildren(...page.filter(Boolean));
  revealOnScroll(main);
  showBarAfter(buy.node.querySelector('.cart-row'), bar);
  if (location.hash === '#product') main.scrollIntoView();   // came from "Learn More" on the other product
}

function toast(text) {
  const t = document.getElementById('toast');
  t.textContent = text;
  t.classList.add('show');
  clearTimeout(t.timer);
  t.timer = setTimeout(() => t.classList.remove('show'), 2600);
}

document.getElementById('offer').addEventListener('click', e => {
  const b = e.target.closest('[data-code]');
  if (b) navigator.clipboard.writeText(b.dataset.code).then(() => toast(`Copied ${b.dataset.code}`), () => {});
});

async function main() {
  let product;
  try {
    product = await getJSON(`products/${productId}.json`);
  } catch (err) {
    document.getElementById('hero').hidden = true;
    document.getElementById('product').replaceChildren(
      el('p', { class: 'loading', text: `Sorry, we couldn't find that product (${askedFor}).` }),
      el('p', { class: 'loading' }, el('a', { href: productUrl('classic-cold-brew'), text: 'See Classic Cold Brew' })));
    console.error(err);
    return;
  }
  const related = (await Promise.all((product.related || []).map(id => getJSON(`products/${id}.json`).catch(() => null))))
    .filter(Boolean);
  renderProduct(product, related);
  startHero([product, ...related]);
  // The banner is extra: if offers.json is missing or broken, the product page still shows.
  getJSON('offers.json').then(cfg => showOffer(cfg.offers || [], product)).catch(err => console.warn('No offer banner:', err));
}

main();
