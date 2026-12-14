// part_a/checkout.js: the order summary and the "Place order" step of checkout.html.
// The cart comes from cart.js, names and prices from the product JSON files, offers from
// offers.json, and every amount from pricing.js. Demo only: nothing is sent and nobody is charged.
import { el, getJSON } from './dom.js';
import { readCart, setQty, clearCart, MAX_QTY } from './cart.js';
import { nowFrom, formatPrice } from './offer.js';
import { priceOrder, COD_FEE, COD_LIMIT } from './pricing.js';
import { canPicture, CAN } from './cans.js';

const params = new URLSearchParams(location.search);
const now = nowFrom(params.get('today'), new Date());
const form = document.getElementById('form');
const summary = document.getElementById('summary');
const products = {};   // id -> product JSON
let offers = [];
let code = '';         // the coupon the shopper applied

const storeUrl = (id = '') => {
  const next = new URLSearchParams();
  if (id) next.set('product', id);
  if (params.get('today')) next.set('today', params.get('today'));
  return `index.html${next.size ? `?${next}` : ''}`;
};
document.getElementById('back').href = document.getElementById('back-link').href = storeUrl();

// The cart as order lines: [{ id, name, price, qty, product }], skipping unknown products.
function orderLines() {
  return readCart().filter(l => products[l.id])
    .map(l => ({ id: l.id, name: products[l.id].short_name, price: products[l.id].price, qty: l.qty, product: products[l.id] }));
}

const payment = () => form.elements.pay.value;

function render() {
  const lines = orderLines();
  if (lines.length === 0) {
    document.getElementById('checkout').replaceChildren(el('div', { class: 'co-empty' },
      el('h1', { text: 'Your cart is empty' }),
      el('p', { class: 'muted', text: 'Add a pack of cold brew and come back here to check out.' }),
      el('a', { class: 'add', href: storeUrl(), text: 'Back to the shop' })));
    return;
  }
  const order = priceOrder(lines, offers, { code, cod: payment() === 'cod', now });

  // Cash on Delivery: only up to ₹2,000 (kb-019). Switch back to online if the order grew past it.
  const codInput = form.querySelector('input[value="cod"]');
  codInput.disabled = !order.codAllowed;
  document.getElementById('cod-note').textContent = order.codAllowed
    ? `₹${COD_FEE} fee · orders up to ${formatPrice(COD_LIMIT)}` : `Only on orders up to ${formatPrice(COD_LIMIT)}`;
  if (!order.codAllowed && codInput.checked) { form.elements.pay.value = 'online'; return render(); }

  const row = (label, amount, cls = '') => el('div', { class: `row ${cls}` }, el('span', { text: label }), el('span', { text: amount }));
  const couponInput = el('input', { name: 'coupon', placeholder: 'Coupon code', 'aria-label': 'Coupon code', value: code, autocomplete: 'off' });
  summary.replaceChildren(
    el('h2', { text: 'Order summary' }),
    el('div', { class: 'co-lines' }, lines.map(l =>
      el('div', { class: 'line' },
        el('div', { class: 'line-pic', style: `background:${l.product.theme.stage}` }, canPicture(l.product, CAN)),
        el('div', { class: 'line-info' },
          el('b', { text: l.product.name }),
          el('span', { class: 'muted', text: `${formatPrice(l.price)} · ${l.product.size}` }),
          el('div', { class: 'line-qty' },
            el('button', { type: 'button', 'aria-label': `One less ${l.name}`, 'data-id': l.id, 'data-qty': l.qty - 1, text: '−' }),
            el('span', { text: l.qty }),
            el('button', { type: 'button', 'aria-label': `One more ${l.name}`, 'data-id': l.id, 'data-qty': Math.min(MAX_QTY, l.qty + 1), text: '+' }),
            el('button', { class: 'remove', type: 'button', 'data-id': l.id, 'data-qty': 0, text: 'Remove' }))),
        el('span', { class: 'line-total', text: formatPrice(l.price * l.qty) })))),
    el('form', { class: 'coupon', id: 'coupon-form' },
      couponInput,
      el('button', { type: 'submit', text: 'Apply' }),
      code && el('button', { type: 'button', class: 'link', 'data-remove-coupon': '', text: 'Remove' })),
    order.coupon.message && el('p', { class: `coupon-msg ${order.coupon.ok ? 'ok' : 'bad'}`, text: order.coupon.message }),
    el('div', { class: 'co-totals' },
      row('Subtotal', formatPrice(order.subtotal)),
      order.deals.map(d => row(d.text, `− ${formatPrice(d.amount)}`, 'saving')),
      order.coupon.ok && row(`Coupon ${order.coupon.code}`, `− ${formatPrice(order.coupon.amount)}`, 'saving'),
      row('Shipping', order.shipping ? formatPrice(order.shipping) : 'Free'),
      order.codFee > 0 && row('Cash on Delivery fee', formatPrice(order.codFee)),
      row('Total', formatPrice(order.total), 'total')),
    el('p', { class: 'muted small', text: 'Inclusive of all taxes. Ships in 1–2 business days; delivery takes 3–7 business days depending on your pincode.' }));
  document.getElementById('place').textContent = `Place order · ${formatPrice(order.total)}`;
}

// Quantity buttons and the coupon box in the summary.
summary.addEventListener('click', e => {
  const b = e.target.closest('[data-id]');
  if (b) { setQty(b.dataset.id, Number(b.dataset.qty)); render(); }
  if (e.target.closest('[data-remove-coupon]')) { code = ''; render(); }
});
summary.addEventListener('submit', e => {
  e.preventDefault();
  code = e.target.elements.coupon.value;
  render();
});
form.addEventListener('change', e => { if (e.target.name === 'pay') render(); });

// Shows a field's own message under it if the browser's checks (required, pattern...) fail.
function checkField(input) {
  const ok = input.checkValidity();
  input.classList.toggle('bad', !ok);
  let msg = input.parentElement.querySelector('.field-msg');
  if (!ok && !msg) { msg = el('span', { class: 'field-msg' }); input.after(msg); }
  if (msg) msg.textContent = ok ? '' : input.dataset.msg;
  return ok;
}

function checkFields() {
  let firstBad = null;
  for (const input of form.querySelectorAll('input[data-msg]')) {
    input.value = input.value.trim();
    if (!checkField(input) && !firstBad) firstBad = input;
  }
  if (firstBad) firstBad.focus();
  return !firstBad;
}

// Once a field has been marked wrong, re-check it as the shopper types, so the message goes away.
form.addEventListener('input', e => { if (e.target.classList.contains('bad')) checkField(e.target); });

form.addEventListener('submit', e => {
  e.preventDefault();
  if (!checkFields()) return;
  const lines = orderLines();
  const order = priceOrder(lines, offers, { code, cod: payment() === 'cod', now });
  const f = form.elements;
  const orderNo = 'DEMO-' + Date.now().toString(36).toUpperCase().slice(-6);
  clearCart();
  document.getElementById('checkout').replaceChildren(el('section', { class: 'co-done' },
    el('p', { class: 'tick-big', 'aria-hidden': 'true', text: '✓' }),
    el('h1', { text: `Thank you, ${f.name.value.split(' ')[0]}!` }),
    el('p', { text: `Your order ${orderNo} is placed.` }),
    el('p', { class: 'muted', text: 'Demo store: this order was not sent anywhere and no payment was taken.' }),
    el('div', { class: 'co-totals' },
      lines.map(l => el('div', { class: 'row' }, el('span', { text: `${l.qty} × ${l.product.name}` }), el('span', { text: formatPrice(l.price * l.qty) }))),
      order.deals.map(d => el('div', { class: 'row saving' }, el('span', { text: d.text }), el('span', { text: `− ${formatPrice(d.amount)}` }))),
      order.coupon.ok && el('div', { class: 'row saving' }, el('span', { text: `Coupon ${order.coupon.code}` }), el('span', { text: `− ${formatPrice(order.coupon.amount)}` })),
      el('div', { class: 'row' }, el('span', { text: 'Shipping' }), el('span', { text: order.shipping ? formatPrice(order.shipping) : 'Free' })),
      order.codFee > 0 && el('div', { class: 'row' }, el('span', { text: 'Cash on Delivery fee' }), el('span', { text: formatPrice(order.codFee) })),
      el('div', { class: 'row total' }, el('span', { text: payment() === 'cod' ? 'To pay on delivery' : 'Total' }), el('span', { text: formatPrice(order.total) }))),
    el('p', { class: 'muted', text: `Delivering to ${f.address.value}, ${f.city.value} ${f.pincode.value}. Ships in 1–2 business days.` }),
    el('a', { class: 'add', href: storeUrl(), text: 'Continue shopping' })));
  scrollTo(0, 0);
});

async function main() {
  offers = (await getJSON('offers.json').catch(() => ({ offers: [] }))).offers || [];
  const ids = [...new Set([...readCart().map(l => l.id), 'classic-cold-brew'])];
  await Promise.all(ids.map(async id => { products[id] = await getJSON(`products/${id}.json`).catch(() => null); }));
  for (const id of ids) if (!products[id]) delete products[id];
  render();
}

main();
