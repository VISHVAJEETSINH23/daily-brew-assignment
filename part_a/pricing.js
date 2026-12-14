// part_a/pricing.js: what an order costs. Plain functions with no page code, so node can test them.
// The rules are the ones in the knowledge base, and offers.json says which offers run when:
//   kb-015  shipping is free above ₹499, else ₹49
//   kb-014  BREW15: flat 15% off orders above ₹999, one coupon per order
//   kb-019  Cash on Delivery on orders up to ₹2,000, with a ₹30 fee
import { isActive, formatPrice } from './offer.js';

export const SHIPPING_FEE = 49;
export const FREE_SHIPPING_ABOVE = 499;
export const COD_FEE = 30;
export const COD_LIMIT = 2000;

const sum = values => values.reduce((total, v) => total + v, 0);
const appliesTo = (offer, id) => offer.products === 'all' || (offer.products || []).includes(id);

// A coupon code typed at checkout. Only one per order (kb-014), so this checks just the one code.
function checkCoupon(code, offers, orderValue, lines, now) {
  const wanted = code.trim().toUpperCase();
  if (!wanted) return { code: '', amount: 0, message: '' };
  const offer = offers.find(o => o.code && o.code.toUpperCase() === wanted);
  if (!offer || !isActive(offer, now) || !offer.percent_off) {
    return { code: wanted, amount: 0, message: 'This code is not valid right now.' };
  }
  if (!lines.some(line => appliesTo(offer, line.id))) {
    return { code: wanted, amount: 0, message: 'This code does not apply to the items in your cart.' };
  }
  const min = offer.min_order || 0;
  if (orderValue <= min) {
    return { code: wanted, amount: 0,
             message: `${offer.code} works on orders above ${formatPrice(min)}. Add ${formatPrice(min + 1 - orderValue)} more.` };
  }
  return { code: offer.code, amount: Math.round(orderValue * offer.percent_off / 100), ok: true,
           message: `${offer.code} applied: ${offer.percent_off}% off.` };
}

// lines: [{ id, name, price, qty }]. Returns every amount the order summary shows, in rupees.
export function priceOrder(lines, offers, { code = '', cod = false, now = new Date() } = {}) {
  const subtotal = sum(lines.map(line => line.price * line.qty));

  // "Buy 2, get 1 free" style deals: every (buy + get) cans of that product, `get` of them are free.
  const deals = [];
  for (const line of lines) {
    const offer = offers.find(o => o.deal && appliesTo(o, line.id) && isActive(o, now));
    if (!offer) continue;
    const free = Math.floor(line.qty / (offer.deal.buy + offer.deal.get)) * offer.deal.get;
    if (free > 0) deals.push({ text: `Buy ${offer.deal.buy}, get ${offer.deal.get} free (${line.name})`, amount: free * line.price });
  }

  const afterDeals = subtotal - sum(deals.map(d => d.amount));
  const coupon = checkCoupon(code, offers, afterDeals, lines, now);
  const items = afterDeals - coupon.amount;
  const shipping = lines.length === 0 || items > FREE_SHIPPING_ABOVE ? 0 : SHIPPING_FEE;
  const codAllowed = items + shipping <= COD_LIMIT;
  const codFee = cod && codAllowed ? COD_FEE : 0;
  return { subtotal, deals, coupon, shipping, codAllowed, codFee, total: items + shipping + codFee };
}
