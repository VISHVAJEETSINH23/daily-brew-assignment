// part_a/offer.js: the logic behind the page, with no DOM, so `node --test` can check it.

// Is this offer on right now? Off if disabled, or if a date is missing or mistyped:
// a typo in offers.json should hide the banner, not show it forever.
export function isActive(offer, now) {
  if (!offer || offer.enabled === false) return false;
  const start = new Date(offer.start);
  const end = new Date(offer.end);
  if (isNaN(start) || isNaN(end)) return false;
  return start <= now && now <= end;
}

// The first offer in offers.json that covers this product and is on now. List order = priority.
export function offerFor(offers, productId, now) {
  return offers.find(o => (o.products === 'all' || (o.products || []).includes(productId))
                          && isActive(o, now)) || null;
}

// "What if today were ...?" for checking the banner: ?today=2026-12-25 means noon that day, IST.
// Anything else (or nothing) means the real clock.
export function nowFrom(todayParam, realNow) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(todayParam || '')) return realNow;
  const d = new Date(`${todayParam}T12:00:00+05:30`);
  return isNaN(d) ? realNow : d;
}

export function discountPercent(price, mrp) {
  return mrp > price ? Math.round((mrp - price) / mrp * 100) : 0;
}

export function ratingSummary(reviews) {
  if (!reviews || !reviews.length) return { average: 0, count: 0 };
  const total = reviews.reduce((sum, r) => sum + r.rating, 0);
  return { average: Math.round(total / reviews.length * 10) / 10, count: reviews.length };
}

export function formatPrice(rupees) {
  return '₹' + rupees.toLocaleString('en-IN');
}

// "31 Dec", in Indian time, for "Offer ends 31 Dec".
export function endLabel(offer) {
  return new Date(offer.end).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' });
}
