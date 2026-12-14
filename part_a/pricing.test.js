// part_a/pricing.test.js: run with  node --test "part_a/*.test.js"
// Checks the order maths against the knowledge-base rules, using the real offers.json.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { priceOrder } from './pricing.js';

const { offers } = JSON.parse(readFileSync(new URL('./offers.json', import.meta.url), 'utf8'));
const classic = qty => ({ id: 'classic-cold-brew', name: 'Classic', price: 540, qty });
const hazelnut = qty => ({ id: 'hazelnut-cold-brew', name: 'Hazelnut', price: 600, qty });
const DEC_10 = new Date('2026-12-10T12:00:00+05:30');   // BREW15 on, Hazelnut launch not yet
const DEC_16 = new Date('2026-12-16T12:00:00+05:30');   // both on
const JAN_05 = new Date('2027-01-05T12:00:00+05:30');   // nothing on

test('an empty cart costs nothing', () => {
  assert.equal(priceOrder([], offers, { now: DEC_10 }).total, 0);
});

test('shipping is free above ₹499, else ₹49 (kb-015)', () => {
  assert.equal(priceOrder([classic(1)], offers, { now: DEC_10 }).shipping, 0);
  const small = priceOrder([{ id: 'x', name: 'Sample', price: 499, qty: 1 }], offers, { now: DEC_10 });
  assert.equal(small.shipping, 49);
  assert.equal(small.total, 548);
});

test('BREW15 takes 15% off orders above ₹999, in any letter case (kb-014)', () => {
  const two = priceOrder([classic(2)], offers, { code: 'brew15', now: DEC_10 });
  assert.equal(two.coupon.amount, 162);            // 15% of 1080
  assert.equal(two.total, 1080 - 162);
  assert.ok(two.coupon.ok);
});

test('BREW15 says how much more to add below ₹1,000, and is refused outside its dates', () => {
  const one = priceOrder([classic(1)], offers, { code: 'BREW15', now: DEC_10 });
  assert.equal(one.coupon.amount, 0);
  assert.match(one.coupon.message, /Add ₹460 more/);
  assert.equal(priceOrder([classic(2)], offers, { code: 'BREW15', now: JAN_05 }).coupon.amount, 0);
  assert.equal(priceOrder([classic(2)], offers, { code: 'FREE100', now: DEC_10 }).coupon.message, 'This code is not valid right now.');
});

test('Hazelnut launch: buy 2, get 1 free, only 15–21 Dec', () => {
  assert.equal(priceOrder([hazelnut(3)], offers, { now: DEC_16 }).deals[0].amount, 600);
  assert.equal(priceOrder([hazelnut(2)], offers, { now: DEC_16 }).deals.length, 0);
  assert.equal(priceOrder([hazelnut(6)], offers, { now: DEC_16 }).deals[0].amount, 1200);   // 2 free
  assert.equal(priceOrder([hazelnut(3)], offers, { now: DEC_10 }).deals.length, 0);
  assert.equal(priceOrder([classic(3)], offers, { now: DEC_16 }).deals.length, 0);           // Hazelnut only
});

test('the coupon counts the order after the free cans', () => {
  const order = priceOrder([hazelnut(3)], offers, { code: 'BREW15', now: DEC_16 });
  assert.equal(order.coupon.amount, 180);          // 15% of (1800 - 600)
  assert.equal(order.total, 1020);
});

test('Cash on Delivery adds ₹30, only on orders up to ₹2,000 (kb-019)', () => {
  const cod = priceOrder([classic(1)], offers, { cod: true, now: DEC_10 });
  assert.equal(cod.codFee, 30);
  assert.equal(cod.total, 570);
  const big = priceOrder([classic(4)], offers, { cod: true, now: DEC_10 });
  assert.equal(big.codAllowed, false);
  assert.equal(big.codFee, 0);
});
