// part_a/dom.js: two helpers shared by the product page, the cart drawer and the checkout page.

// el('p', {class: 'x', text: 'hi'}, child, child...) -> a DOM element. Text always goes in with
// textContent, so nothing from the JSON files can inject HTML.
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) if (child != null && child !== false) node.append(child);
  return node;
}

export async function getJSON(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${path} (${res.status})`);
  return res.json();
}
