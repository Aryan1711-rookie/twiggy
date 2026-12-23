export const paths = Object.freeze({
  home: '/', genie: '/genie', food: '/food', restaurants: '/restaurants', cart: '/cart',
});
const reverse = new Map(Object.entries(paths).map(([page, path]) => [path, page]));
const legacy = new Map([
  ['/app', '/genie'], ['/app/food', '/food'],
  ['/app/restaurants', '/restaurants'], ['/app/cart', '/cart'],
]);
export function pathFor(page) {
  return Object.hasOwn(paths, page) ? paths[page] : paths.genie;
}
export function resolvePage(pathname) {
  const path = pathname.replace(/\/+$/, '') || '/';
  return reverse.get(legacy.get(path) || path) || 'home';
}
export function redirectFor({ pathname, search = '', hash = '' }) {
  const canonical = pathFor(resolvePage(pathname));
  // Old hash-based bookmarks open Home; ordinary section anchors remain valid.
  if (pathname === '/' && (hash === '#/' || hash.startsWith('#/app'))) return '/' + search;
  return pathname !== canonical ? canonical + search + hash : null;
}
