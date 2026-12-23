/** Browser voice layer: no network calls, tool calls, or automatic submission. */
export const VOICE_LANGUAGES = ['en-IN', 'hi-IN'];

export function voiceSupport(host = globalThis) {
  return {
    input: typeof (host.SpeechRecognition || host.webkitSpeechRecognition) === 'function',
    output: Boolean(host.speechSynthesis && typeof host.SpeechSynthesisUtterance === 'function'),
  };
}

export function mergeDraft(draft, transcript, maxLength = 2000) {
  const text = String(transcript || '').trim();
  const combined = [String(draft || '').trimEnd(), text].filter(Boolean).join(' ');
  return combined.length <= maxLength ? combined : null;
}

export function speechText(text) {
  // Remove presentation syntax, not content. The actual chat text stays intact.
  return String(text || '').replace(/\*\*|__|`{1,3}/g, '').replace(/^\s*[-#]+\s+/gm, '').trim();
}

export function responseLanguage(text, preferred) {
  // Devanagari responses use a Hindi voice. Roman-script Hinglish depends on
  // the installed voice, so expose language selection rather than claiming detection.
  return /[\u0900-\u097F]/u.test(text) ? 'hi-IN' : preferred;
}

export function recognitionError(code) {
  return ({
    'not-allowed': 'Microphone permission denied. Allow it in browser settings, or type your request.',
    'service-not-allowed': 'Speech recognition is unavailable in this browser. You can still type.',
    'audio-capture': 'No microphone was detected. Check your microphone settings.',
    'no-speech': 'No speech was detected. Tap the mic and try again.',
    network: 'The browser speech service could not connect. Try again or type.',
    'language-not-supported': 'This speech language is not supported by your browser.',
    aborted: 'Recording cancelled.',
  })[code] || 'Speech recognition could not complete. You can still type.';
}

export function createVoiceSession({
  host = globalThis,
  onState = () => {},
  onTranscript = () => true,
  maxRecordingMs = 20000,
  stopGraceMs = 5000,
  setTimer = setTimeout,
  clearTimer = clearTimeout,
} = {}) {
  const support = voiceSupport(host);
  let recording = null, utterance = null;
  let disposed = false;
  function publish(patch) { if (!disposed) onState(patch); }

  function cancelSpeech() {
    if (!utterance) return;
    utterance = null;  // ignore stale end/error events
    try { host.speechSynthesis.cancel(); } catch {}
    publish({ speakingId: null });
  }

  function detachRecord(record) {
    if (recording !== record) return false;
    recording = null;
    clearTimer(record.timer);
    record.rec.onstart = record.rec.onresult = record.rec.onerror = record.rec.onend = null;
    return true;
  }

  function abortRecording() {
    const record = recording;
    if (!record || !detachRecord(record)) return;
    try { record.rec.abort(); } catch {}
    publish({ phase: 'idle', notice: '', error: '' });
  }

  function failRecording(record, error) {
    if (!detachRecord(record)) return;
    try { record.rec.abort(); } catch {}
    // Never insert an incomplete transcript after a browser/network error.
    publish({ phase: 'idle', notice: '', error });
  }

  function stopRecording() {
    const record = recording;
    if (!record || record.stopping) return;
    record.stopping = true;
    clearTimer(record.timer);
    publish({ phase: 'finishing', notice: 'Finishing transcription…' });
    try {
      record.rec.stop();
      // Some implementations do not reliably send an end event after stop().
      if (recording === record) record.timer = setTimer(
        () => failRecording(record, 'Speech recognition timed out. Please try again.'), stopGraceMs
      );
    } catch {
      failRecording(record, 'Could not finish the recording. Please try again.');
    }
  }

  function startRecording(language = 'en-IN') {
    if (disposed || recording) return false;
    if (!support.input) {
      publish({ error: 'Voice input is not available in this browser. Please type your message.' });
      return false;
    }
    if (host.isSecureContext === false) {
      publish({ error: 'Microphone access requires HTTPS or localhost.' });
      return false;
    }
    cancelSpeech();
    const Recognition = host.SpeechRecognition || host.webkitSpeechRecognition;
    let record;
    try {
      const rec = new Recognition();
      rec.lang = VOICE_LANGUAGES.includes(language) ? language : 'en-IN';
      rec.continuous = false;
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      record = { rec, final: new Map(), timer: null, stopping: false };
      recording = record;
      rec.onstart = () => {
        if (recording === record && !record.stopping) publish({ phase: 'listening', notice: 'Listening…', error: '' });
      };
      rec.onresult = event => {
        if (recording !== record) return;
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const result = event.results[i];
          if (result.isFinal && result[0]?.transcript) record.final.set(i, result[0].transcript);
        }
      };
      rec.onerror = event => failRecording(record, recognitionError(event.error));
      rec.onend = () => {
        if (!detachRecord(record)) return;
        const text = [...record.final.entries()].sort((a, b) => a[0] - b[0]).map(([, value]) => value.trim()).filter(Boolean).join(' ');
        if (!text) {
          publish({ phase: 'idle', notice: '', error: 'No speech was recognized. Please try again or type.' });
          return;
        }
        let accepted = false;
        try { accepted = onTranscript(text) !== false; } catch {}
        publish({
          phase: 'idle',
          notice: accepted ? 'Review and edit the transcript before pressing Send.' : '',
          error: accepted ? '' : 'The transcript could not fit in your message. Shorten the draft and record again.',
        });
      };
      publish({ phase: 'starting', notice: 'Opening microphone…', error: '' });
      rec.start();
      // Bound every recording, even if the browser's speech-end event stalls.
      if (recording === record && !record.stopping) record.timer = setTimer(stopRecording, maxRecordingMs);
      return true;
    } catch {
      if (record && detachRecord(record)) {
        try { record.rec.abort(); } catch {}
      }
      publish({ phase: 'idle', notice: '', error: 'Could not start recording. Check microphone permissions.' });
      return false;
    }
  }

  function speak(id, text, language = 'en-IN') {
    if (disposed || recording || !support.output) return false;
    const value = speechText(text);
    if (!value) return false;
    cancelSpeech();
    let current;
    try {
      current = new host.SpeechSynthesisUtterance(value);
      current.lang = responseLanguage(value, language);
      current.rate = 0.95;
      current.pitch = 1;
      const voices = host.speechSynthesis.getVoices?.() || [];
      const lang = current.lang.toLowerCase();
      const voice = voices.find(v => v.lang?.toLowerCase() === lang && v.localService)
        || voices.find(v => v.lang?.toLowerCase() === lang)
        || voices.find(v => v.lang?.toLowerCase().startsWith(lang.split('-')[0]));
      if (voice) current.voice = voice;
      let ended = false;
      const finish = error => {
        if (ended || utterance !== current) return;
        ended = true; utterance = null;
        publish({ speakingId: null, ...(error ? { error } : {}) });
      };
      current.onend = () => finish();
      current.onerror = event => finish(event.error === 'interrupted' || event.error === 'canceled' ? '' : 'Voice playback failed. You can read the text response.');
      utterance = current;
      publish({ speakingId: id, error: '' });
      host.speechSynthesis.speak(current);
      return true;
    } catch {
      if (utterance === current) utterance = null;
      publish({ speakingId: null, error: 'Voice playback is unavailable. Read the text response instead.' });
      return false;
    }
  }

  function stopAll() { abortRecording(); cancelSpeech(); }
  function dispose() { disposed = true; stopAll(); }

  return { support, startRecording, stopRecording, abortRecording, speak, cancelSpeech, stopAll, dispose };
}
