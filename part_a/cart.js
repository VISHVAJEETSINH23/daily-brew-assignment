// part_a/cart.js: the cart, kept in the browser's localStorage so it survives a reload and the
// checkout page (checkout.html) sees the same items. It stores only product ids and quantities;
// names and prices are always read fresh from the product JSON files.
// Every change fires a 'cart:change' event on document, which the cart badges listen to.
const KEY = 'dailybrew-cart';
export const MAX_QTY = 10;

export function readCart() {
  try {
    const lines = JSON.parse(localStorage.getItem(KEY)) || [];
    return lines.filter(l => typeof l.id === 'string' && Number.isInteger(l.qty) && l.qty > 0);
  } catch {
    return [];   // nothing saved yet, or something unreadable: start empty
  }
}

function save(lines) {
  localStorage.setItem(KEY, JSON.stringify(lines));
  document.dispatchEvent(new CustomEvent('cart:change', { detail: { lines, count: countItems(lines) } }));
}

export const countItems = lines => lines.reduce((total, l) => total + l.qty, 0);

export function addItem(id, qty = 1) {
  const lines = readCart();
  const line = lines.find(l => l.id === id);
  if (line) line.qty = Math.min(MAX_QTY, line.qty + qty);
  else lines.push({ id, qty: Math.min(MAX_QTY, qty) });
  save(lines);
}

// qty 0 removes the line.
export function setQty(id, qty) {
  const lines = readCart().map(l => (l.id === id ? { ...l, qty: Math.min(MAX_QTY, qty) } : l)).filter(l => l.qty > 0);
  save(lines);
}

export function clearCart() {
  save([]);
}
