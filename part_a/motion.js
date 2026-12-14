// part_a/motion.js: small animation helpers for the product page. Each one skips the motion
// (and just shows the end state) when the visitor's system asks for reduced motion.
export const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

// Adds .in to each [data-reveal] element the first time it scrolls into view; CSS animates it.
export function revealOnScroll(root) {
  const items = root.querySelectorAll('[data-reveal]');
  if (reduced) { items.forEach(n => n.classList.add('in')); return; }
  const io = new IntersectionObserver(entries => {
    for (const e of entries) if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
  }, { threshold: .15, rootMargin: '0px 0px -5% 0px' });
  items.forEach(n => io.observe(n));
}

// Flies `node` from the box `from` (a DOMRect) in an arc into the middle of element `to`, then done().
export function flyTo(node, from, to, done) {
  if (reduced) { done(); return; }
  const end = to.getBoundingClientRect();
  Object.assign(node.style, { position: 'fixed', left: `${from.left}px`, top: `${from.top}px`, width: `${from.width}px`,
                              zIndex: 40, pointerEvents: 'none', margin: 0 });
  document.body.append(node);
  const dx = end.left + end.width / 2 - (from.left + from.width / 2);
  const dy = end.top + end.height / 2 - (from.top + from.height / 2);
  const endScale = Math.max(.06, (end.height * 1.1) / from.height);
  const frames = [];
  for (let i = 0; i <= 14; i++) {              // up first, then down into the cart
    const t = i / 14, lift = -Math.sin(Math.PI * t) * 140;
    frames.push({ transform: `translate(${dx * t}px, ${dy * t + lift}px) rotate(${t * 16}deg) scale(${1 + (endScale - 1) * t})`,
                  opacity: t > .88 ? (1 - t) / .12 : 1 });
  }
  node.animate(frames, { duration: 1000, easing: 'cubic-bezier(.45,.05,.3,1)' }).finished
    .then(() => { node.remove(); done(); });
}

// A quick squash-and-stretch, for the cart when something lands in it.
export function bump(node) {
  if (reduced) return;
  node.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.18, .86)', offset: .3 },
                { transform: 'scale(.94, 1.08)', offset: .6 }, { transform: 'scale(1)' }],
               { duration: 520, easing: 'ease-out' });
}
