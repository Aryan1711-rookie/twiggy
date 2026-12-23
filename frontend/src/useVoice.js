import { useCallback, useEffect, useRef, useState } from 'react';
import { createVoiceSession, voiceSupport } from './voice.mjs';
import { createAudioRecorder, microphoneSupport, requestTranscript } from './groqVoice.mjs';

export function useVoice({ active, onTranscript, token }) {
  const [language, setLanguage] = useState('auto');
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [state, setState] = useState({ phase: 'idle', speakingId: null, notice: '', error: '' });
  const session = useRef(null), latest = useRef(null);
  latest.current = { active, onTranscript, language, autoSpeak, token };

  useEffect(() => {
    const onState = patch => setState(previous => ({ ...previous, ...patch }));
    const speech = createVoiceSession({ onState });
    const recorder = createAudioRecorder({
      onState,
      onTranscript: text => latest.current.active && latest.current.onTranscript(text),
      transcribe: (blob, lang, signal) => requestTranscript(blob, lang, latest.current.token, signal),
    });
    const stop = () => { recorder.abortRecording(); speech.cancelSpeech(); };
    session.current = { speech, recorder, stop };
    const onVisibility = () => { if (document.hidden) stop(); };
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      document.removeEventListener('visibilitychange', onVisibility);
      recorder.dispose();
      speech.dispose();
      session.current = null;
    };
  }, []);

  const stopAll = useCallback(() => {
    session.current?.stop();
    setState(previous => ({ ...previous, phase: 'idle', speakingId: null, notice: '', error: '' }));
  }, []);
  useEffect(() => { if (!active) stopAll(); }, [active, stopAll]);
  // Abort recording on account change.
  useEffect(() => { stopAll(); }, [token, stopAll]);

  const toggleMic = () => {
    if (!active || !session.current) return;
    const { recorder, speech } = session.current;
    if (recorder.busy()) recorder.stopRecording();
    else { speech.cancelSpeech(); void recorder.startRecording(language); }
  };
  const playbackLanguage = () => latest.current.language === 'auto' ? 'en-IN' : latest.current.language;
  const play = (id, text) => {
    if (!latest.current.active || document.hidden || session.current?.recorder.busy()) return;
    if (state.speakingId === id) session.current?.speech.cancelSpeech();
    else session.current?.speech.speak(id, text, playbackLanguage());
  };
  const speakFinal = useCallback((id, text) => {
    if (latest.current.active && latest.current.autoSpeak && !document.hidden && !session.current?.recorder.busy()) {
      session.current?.speech.speak(id, text, latest.current.language === 'auto' ? 'en-IN' : latest.current.language);
    }
  }, []);
  function toggleAutoSpeak() {
    if (autoSpeak) session.current?.speech.cancelSpeech();
    setAutoSpeak(value => !value);
  }
  return {
    ...voiceSupport(), input: microphoneSupport(), ...state, language, setLanguage, autoSpeak, toggleAutoSpeak,
    recording: state.phase !== 'idle', toggleMic, play, speakFinal, stopAll,
  };
}
