// part_a/offer.test.js: run with  node --test part_a/offer.test.js  (Node 18+, no packages).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isActive, offerFor, nowFrom, discountPercent, ratingSummary } from './offer.js';

const read = name => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const ist = text => new Date(`${text}+05:30`);
const offer = { enabled: true, products: 'all', start: '2026-12-01T00:00:00+05:30', end: '2026-12-31T23:59:59+05:30' };

test('banner shows inside its dates, including the first and last second', () => {
  assert.equal(isActive(offer, ist('2026-12-01T00:00:00')), true);
  assert.equal(isActive(offer, ist('2026-12-15T12:00:00')), true);
  assert.equal(isActive(offer, ist('2026-12-31T23:59:59')), true);
});

test('banner hides itself before the start and after the end', () => {
  assert.equal(isActive(offer, ist('2026-11-30T23:59:59')), false);
  assert.equal(isActive(offer, ist('2027-01-01T00:00:00')), false);
});

test('a disabled offer or a mistyped date never shows', () => {
  assert.equal(isActive({ ...offer, enabled: false }, ist('2026-12-15T12:00:00')), false);
  assert.equal(isActive({ ...offer, end: '31/12/2026' }, ist('2026-12-15T12:00:00')), false);
  assert.equal(isActive({ ...offer, start: undefined }, ist('2026-12-15T12:00:00')), false);
});

test('the first active offer for the product wins; other products are not affected', () => {
  const { offers } = read('./offers.json');
  const during = ist('2026-12-16T12:00:00');  // hazelnut launch week
  const before = ist('2026-12-13T12:00:00');  // before launch week
  assert.equal(offerFor(offers, 'hazelnut-cold-brew', during).id, 'hazelnut-launch');
  assert.equal(offerFor(offers, 'classic-cold-brew', during).id, 'brew15');
  assert.equal(offerFor(offers, 'hazelnut-cold-brew', before).id, 'brew15');
  assert.equal(offerFor(offers, 'classic-cold-brew', ist('2027-01-05T12:00:00')), null);
});

test('every date in offers.json is valid and ends after it starts', () => {
  for (const o of read('./offers.json').offers) {
    assert.ok(new Date(o.start) < new Date(o.end), o.id);
  }
});

test('?today= is only used when it is a real YYYY-MM-DD date', () => {
  const real = new Date('2026-12-13T12:00:00Z');
  assert.equal(nowFrom('2026-12-25', real).toISOString(), '2026-12-25T06:30:00.000Z');  // noon IST
  assert.equal(nowFrom('tomorrow', real), real);
  assert.equal(nowFrom(null, real), real);
});

test('discount and rating maths', () => {
  assert.equal(discountPercent(540, 600), 10);
  assert.equal(discountPercent(600, 600), 0);
  assert.deepEqual(ratingSummary([{ rating: 5 }, { rating: 4 }, { rating: 4 }]), { average: 4.3, count: 3 });
  assert.deepEqual(ratingSummary([]), { average: 0, count: 0 });
});

test('both product files have everything the template needs', () => {
  for (const id of ['classic-cold-brew', 'hazelnut-cold-brew']) {
    const p = read(`./products/${id}.json`);
    assert.equal(p.id, id);
    for (const key of ['name', 'size', 'tagline', 'shipping_note', 'unit_name']) assert.ok(p[key], `${id}: ${key}`);
    assert.ok(p.price > 0 && p.mrp >= p.price && p.units > 0, `${id}: prices`);
    assert.equal(p.benefits.length, 3, `${id}: 3 benefits`);
    assert.equal(p.faqs.length, 4, `${id}: 4 FAQs`);
    assert.ok(p.ingredients.items.length > 0 && p.how_to_serve.length > 0 && p.reviews.length > 0, id);
    for (const r of p.reviews) assert.ok(r.rating >= 1 && r.rating <= 5, `${id}: rating`);
    for (const other of p.related) read(`./products/${other}.json`);  // related products must exist
    // the slider and page colours, and the can photo with its printed strips
    for (const key of ['stage', 'surface', 'ink', 'muted', 'accent', 'accent_ink', 'glow']) assert.match(p.theme[key], /^#[0-9a-f]{6}$/, `${id}: theme.${key}`);
    assert.equal(p.hero_lines.length, 2, `${id}: 2 hero lines`);
    for (const key of ['photo', 'still', 'clip', 'alt', 'ink', 'ink_edge']) assert.ok(p.can[key], `${id}: can.${key}`);
    for (const strip of p.can.prints) assert.ok(typeof strip[0] === 'string' && strip.slice(2).every(Number.isFinite), `${id}: strip`);
  }
});

test('Classic matches the brief: Rs 540, MRP Rs 600, 200 ml x 6', () => {
  const p = read('./products/classic-cold-brew.json');
  assert.equal(p.name, 'Daily Brew Classic Cold Brew');
  assert.equal(p.size, '200 ml × 6 pack');
  assert.equal(p.price, 540);
  assert.equal(p.mrp, 600);
});
