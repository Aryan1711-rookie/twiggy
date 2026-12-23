import { apiUrl } from "./apiBase.mjs";

export function microphoneSupport(host = globalThis) {
  return Boolean(host.isSecureContext !== false &&
    host.navigator?.mediaDevices?.getUserMedia && host.MediaRecorder);
}

export async function requestTranscript(blob, language, token, signal, fetcher = fetch) {
  if (!token) throw new Error('Sign in again to use voice input.');
  const format = blob.type.split(';')[0];
  const extension = format.includes('mp4') ? 'mp4' : format.includes('ogg') ? 'ogg' : format.includes('wav') ? 'wav' : 'webm';
  const form = new FormData();
  form.append('file', blob, 'recording.' + extension);
  form.append('language', language === 'hi-IN' ? 'hi' : language === 'en-IN' ? 'en' : 'auto');
  const response = await fetcher(apiUrl('/api/voice/transcribe'), {
    method: 'POST', headers: { Authorization: 'Bearer ' + token }, body: form, signal,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(
    response.status === 401 ? 'Session expired. Sign in again.' :
    typeof data.detail === 'string' ? data.detail : 'Groq transcription unavailable (HTTP ' + response.status + '). Check the backend.'
  );
  if (typeof data.text !== 'string' || !data.text.trim()) throw new Error('No speech detected. Please try again.');
  return data.text.trim();
}

export function createAudioRecorder({
  host = globalThis, onState = () => {}, onTranscript, transcribe,
  setTimer = setTimeout, clearTimer = clearTimeout,
}) {
  let current = null, disposed = false;
  const publish = patch => { if (!disposed) onState(patch); };
  const release = record => {
    try { record.stream?.getTracks().forEach(track => track.stop()); } catch {}
    record.stream = null;
  };
  function cleanup(record) {
    if (current !== record) return false;
    current = null;
    clearTimer(record.timer);
    record.abort?.abort();
    if (record.rec) {
      record.rec.ondataavailable = record.rec.onstop = record.rec.onerror = null;
      try { if (record.rec.state !== 'inactive') record.rec.stop(); } catch {}
    }
    release(record);
    return true;
  }
  function fail(record, error) {
    if (cleanup(record)) publish({ phase: 'idle', notice: '', error });
  }
  function abortRecording() {
    if (current && cleanup(current)) publish({ phase: 'idle', notice: '', error: '' });
  }
  async function finish(record) {
    if (current !== record) return;
    clearTimer(record.timer);
    release(record);
    const type = record.rec.mimeType || record.chunks[0]?.type || 'audio/webm';
    const blob = new Blob(record.chunks, { type });
    record.chunks = [];
    if (!blob.size) return fail(record, 'No audio was recorded. Please try again.');
    if (blob.size > 2 * 1024 * 1024) return fail(record, 'Recording is too large. Speak for a shorter time.');
    record.phase = 'transcribing';
    record.abort = new AbortController();
    publish({ phase: 'transcribing', notice: 'Transcribing with Groq...', error: '' });
    record.timer = setTimer(() => fail(record, 'Transcription took too long. Try a shorter message.'), 90000);
    try {
      const text = await transcribe(blob, record.language, record.abort.signal);
      if (!cleanup(record)) return;
      let accepted = false; try { accepted = onTranscript(text) !== false; } catch {}
      publish({ phase: 'idle', notice: accepted ? 'Review and edit the transcript before pressing Send.' : '',
        error: accepted ? '' : 'Transcript could not fit. Shorten your draft and record again.' });
    } catch (error) {
      if (current === record) fail(record, error.message || 'Could not transcribe. Try again or type.');
    }
  }
  function stopRecording() {
    const record = current;
    if (!record) return;
    if (record.phase === 'starting') return abortRecording();
    if (record.phase !== 'listening') return;
    clearTimer(record.timer);
    record.phase = 'finishing';
    publish({ phase: 'finishing', notice: 'Finishing recording...', error: '' });
    record.timer = setTimer(() => fail(record, 'Could not finish recording. Try again.'), 5000);
    try { record.rec.stop(); } catch { fail(record, 'Could not stop recording. Try again.'); }
  }
  async function startRecording(language) {
    if (disposed || current) return;
    if (!microphoneSupport(host)) {
      publish({ error: 'Microphone recording needs a supported browser on HTTPS or localhost.' });
      return;
    }
    const record = { phase: 'starting', language, stream: null, chunks: [], timer: null };
    current = record;
    publish({ phase: 'starting', notice: 'Opening microphone...', error: '' });
    try {
      const stream = await host.navigator.mediaDevices.getUserMedia({ audio: true });
      record.stream = stream;
      if (current !== record) { release(record); return; }
      const Recorder = host.MediaRecorder;
      const mimeType = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4']
        .find(type => Recorder.isTypeSupported?.(type));
      const rec = new Recorder(stream, mimeType ? { mimeType } : undefined);
      record.rec = rec;
      rec.ondataavailable = event => {
        if (current === record && event.data?.size) record.chunks.push(event.data);
      };
      rec.onstop = () => { if (current === record) void finish(record); };
      rec.onerror = () => fail(record, 'Microphone recording failed. Try again or type.');
      rec.start();
      record.phase = 'listening';
      publish({ phase: 'listening', notice: 'Recording. Tap stop when finished (maximum 20 seconds).', error: '' });
      record.timer = setTimer(stopRecording, 20000);
    } catch (error) {
      fail(record, error?.name === 'NotAllowedError' ? 'Microphone permission denied. Allow access in browser settings.' :
        'Could not open the microphone. Check your audio input and permissions.');
    }
  }
  return { startRecording, stopRecording, abortRecording, busy: () => Boolean(current),
    dispose() { disposed = true; abortRecording(); } };
}
