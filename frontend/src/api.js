import { readEvents } from './sse.mjs';
import { apiUrl } from './apiBase.mjs';

export class ApiError extends Error {
  constructor(message, status, retryAfter) {
    super(message); this.status = status; this.retryAfter = retryAfter;
  }
}
const errorMessage = (detail) => {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map(x => x.msg).join('; ');
  return detail?.message || detail?.detail || 'The request could not be completed.';
};
async function checkResponse(response) {
  if (response.ok) return response;
  const data = await response.json().catch(() => ({}));
  throw new ApiError(errorMessage(data.detail ?? data.message), response.status,
    data.retry_after_seconds ?? data.detail?.retry_after_seconds ?? response.headers.get('Retry-After'));
}
function headers(token) {
  return { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) };
}
export async function api(path, token, body, signal) {
  const response = await checkResponse(await fetch(apiUrl(path), {
    method: body === undefined ? 'GET' : 'POST', headers: headers(token), signal,
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  }));
  return response.json();
}
export async function streamChat(token, message, conversationId, signal, onEvent) {
  const response = await checkResponse(await fetch(apiUrl('/api/agent/chat/stream'), {
    method: 'POST', headers: { ...headers(token), Accept: 'text/event-stream' }, signal,
    body: JSON.stringify({ message, conversation_id: conversationId || null }),
  }));
  let final = false, done = false, reportedError;
  await readEvents(response.body, (event, data) => {
    if (event === 'final') final = true;
    if (event === 'done') done = true;
    if (event === 'error') reportedError = new ApiError(errorMessage(data.message || data.detail), data.status_code, data.retry_after_seconds);
    onEvent(event, data);
  });
  if (reportedError) throw reportedError;
  if (!final || !done) throw new Error('The connection ended before Genie finished. Check your cart and orders before trying again.');
}
