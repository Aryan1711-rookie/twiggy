// Only the non-secret API origin is compiled into production JS.
const base = (import.meta.env?.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
export const apiUrl = (path) => base + path;
