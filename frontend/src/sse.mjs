// The endpoint streams POST responses; EventSource cannot send this request.
export async function readEvents(stream, onEvent) {
  if (!stream) throw new Error('The server returned no event stream.');
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  const consume = (frame) => {
    let event = 'message';
    const data = [];
    for (const line of frame.split(/\r?\n/)) {
      if (line.startsWith('event:')) event = line.slice(6).trim();
      else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''));
    }
    if (data.length) onEvent(event, JSON.parse(data.join('\n')));
  };
  const drain = () => {
    let match;
    while ((match = /\r?\n\r?\n/.exec(buffer))) {
      const frame = buffer.slice(0, match.index);
      buffer = buffer.slice(match.index + match[0].length);
      consume(frame);
    }
  };
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      drain();
    }
    buffer += decoder.decode();
    drain();
    if (buffer.trim()) throw new Error('The event stream ended mid-message.');
  } finally { reader.releaseLock(); }
}
