// part_a/cart-drawer.js: the cart that slides in from the right on the product page.
// It lists what is in cart.js (names and prices read fresh from the product JSON files), lets the
// shopper change amounts or remove a line, and links to checkout.html.
import { el, getJSON } from './dom.js';
import { readCart, setQty, MAX_QTY } from './cart.js';
import { formatPrice } from './offer.js';
import { FREE_SHIPPING_ABOVE } from './pricing.js';
import { canPicture, CAN } from './cans.js';

const products = {};   // id -> product JSON, loaded once
async function product(id) {
  if (!(id in products)) products[id] = await getJSON(`products/${id}.json`).catch(() => null);
  return products[id];
}

export function makeCartDrawer(checkoutUrl) {
  const list = el('div', { class: 'drawer-list' });
  const foot = el('div', { class: 'drawer-foot' });
  const close = el('button', { class: 'drawer-close', type: 'button', 'aria-label': 'Close cart', text: '×' });
  const panel = el('aside', { class: 'drawer-panel', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Your cart' },
    el('div', { class: 'drawer-head' }, el('h2', { text: 'Your cart' }), close), list, foot);
  const root = el('div', { class: 'drawer', hidden: '' }, el('div', { class: 'drawer-backdrop', 'data-close': '' }), panel);
  let opener = null;

  async function render() {
    const lines = [];
    for (const { id, qty } of readCart()) {
      const p = await product(id);
      if (p) lines.push({ p, qty });
      else setQty(id, 0);   // a product that no longer exists: drop it
    }
    if (lines.length === 0) {
      list.replaceChildren(el('p', { class: 'drawer-empty', text: 'Your cart is empty.' }));
      foot.replaceChildren(el('button', { class: 'add', type: 'button', 'data-close': '', text: 'Continue shopping' }));
      return;
    }
    list.replaceChildren(...lines.map(({ p, qty }) =>
      el('div', { class: 'line' },
        el('div', { class: 'line-pic', style: `background:${p.theme.stage}` }, canPicture(p, CAN)),
        el('div', { class: 'line-info' },
          el('b', { text: p.name }),
          el('span', { class: 'muted', text: `${formatPrice(p.price)} · ${p.size}` }),
          el('div', { class: 'line-qty' },
            el('button', { type: 'button', 'aria-label': `One less ${p.short_name}`, 'data-id': p.id, 'data-qty': qty - 1, text: '−' }),
            el('span', { text: qty }),
            el('button', { type: 'button', 'aria-label': `One more ${p.short_name}`, 'data-id': p.id, 'data-qty': Math.min(MAX_QTY, qty + 1), text: '+' }),
            el('button', { class: 'remove', type: 'button', 'data-id': p.id, 'data-qty': 0, text: 'Remove' }))),
        el('span', { class: 'line-total', text: formatPrice(p.price * qty) }))));
    const subtotal = lines.reduce((total, { p, qty }) => total + p.price * qty, 0);
    const toFree = FREE_SHIPPING_ABOVE + 1 - subtotal;
    foot.replaceChildren(
      el('p', { class: 'ship-note', text: toFree > 0 ? `Add ${formatPrice(toFree)} more for free shipping.` : 'Shipping is free on this order.' }),
      el('div', { class: 'row' }, el('span', { text: 'Subtotal' }), el('b', { text: formatPrice(subtotal) })),
      el('p', { class: 'muted small', text: 'Offers, coupon and delivery are worked out at checkout.' }),
      el('a', { class: 'add checkout-link', href: checkoutUrl, text: 'Checkout' }));
  }

  function open() {
    opener = document.activeElement;
    render();
    root.hidden = false;
    requestAnimationFrame(() => root.classList.add('open'));   // next frame, so the slide-in animates
    close.focus();
  }
  function shut() {
    root.classList.remove('open');
    setTimeout(() => { root.hidden = true; }, 300);
    if (opener) opener.focus();
  }

  root.addEventListener('click', e => {
    const b = e.target.closest('[data-id]');
    if (b) setQty(b.dataset.id, Number(b.dataset.qty));
    else if (e.target.closest('[data-close]') || e.target === close) shut();
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !root.hidden) shut(); });
  document.addEventListener('cart:change', () => { if (!root.hidden) render(); });
  document.body.append(root);
  return { open };
}
