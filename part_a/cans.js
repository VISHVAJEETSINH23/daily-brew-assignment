// part_a/cans.js: the can photos and the "printed" strips that put our text on them.
// Used by the slider (hero.js) and by the product page (product.js).
// The photos and clips are AI-generated (Higgsfield) and served from their CDN. They were made for
// another made-up brand, so every picture gets strips over the old text (see .print in hero.css).

const BASE = 'https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/';
export const photoURL = (file, width) =>
  `https://images.higgs.ai/?default=1&output=webp&url=${encodeURIComponent(BASE + file)}&w=${width}&q=85`;
export const clipURL = file => BASE + file;

// [text, style, x, y, w, h, dy] in photo pixels (2048 x 1280). A strip covers the box x, y, w, h,
// shows the can's own surface copied from dy pixels lower (or higher, if negative) and writes the
// text on it. The same brand strip goes on every can; each product's JSON lists its other strips.
const BRAND = ['Daily Brew', 'brand', 822, 258, 188, 72, -72];

export function printStrips(product) {
  return [BRAND, ...product.can.prints].map(([text, style, x, y, w, h, dy]) => {
    const strip = document.createElement('span');
    strip.className = 'print ' + style;
    strip.setAttribute('aria-hidden', 'true');
    strip.style.cssText = `--x:${x};--y:${y};--w:${w};--h:${h};--dy:${dy}`;
    const ink = document.createElement('i');
    ink.textContent = text;
    strip.append(ink);
    return strip;
  });
}

// The CSS variables a photo and its strips need.
export function setPhotoVars(node, product) {
  node.style.setProperty('--img', `url("${photoURL(product.can.photo, 2048)}")`);
  node.style.setProperty('--canInk', product.can.ink);
  node.style.setProperty('--canEdge', product.can.ink_edge);
}

// Crops of the photo, [x, y, w, h] in photo pixels: the whole scene, or just the can.
export const SCENE = [560, 80, 980, 700];
export const CAN = [796, 120, 244, 592];

// A cropped window onto the photo, strips included. It scales with the width it is given.
export function canPicture(product, crop = SCENE, label = '') {
  const [x, y, w, h] = crop;
  const box = document.createElement('div');
  box.className = 'can-pic';
  box.style.cssText = `--cx:${x};--cy:${y};--cw:${w};--ch:${h}`;
  setPhotoVars(box, product);
  if (label) { box.setAttribute('role', 'img'); box.setAttribute('aria-label', label); }
  const plate = document.createElement('div');
  plate.className = 'can-plate';
  plate.append(...printStrips(product));
  box.append(plate);
  return box;
}
