import { AudioLines, Mic, MicOff, Square, Volume2, VolumeX } from 'lucide-react';
import './voice.css';

export function VoiceSettings({ voice, disabled }) {
  const hint = !voice.input
    ? 'Voice input is unavailable in this browser. Type your request instead.'
    : 'Tap the mic to record. Audio is sent to Groq for transcription.';
  return <div className="tg-voice-settings">
    <div className="tg-voice-options">
      <label className="tg-voice-language">
        <AudioLines size={15} aria-hidden="true"/>
        <select aria-label="Voice language" value={voice.language} onChange={e=>voice.setLanguage(e.target.value)} disabled={disabled || voice.recording || voice.speakingId !== null}>
          <option value="auto">Auto / Hinglish</option>
          <option value="en-IN">English (India)</option>
          <option value="hi-IN">Hindi</option>
        </select>
      </label>
      {voice.recording && <button type="button" className="tg-voice-auto" onClick={voice.stopAll}>Discard recording</button>}
      {voice.output && <button type="button" className={'tg-voice-auto '+(voice.autoSpeak?'active':'')} aria-pressed={voice.autoSpeak} onClick={voice.toggleAutoSpeak} disabled={disabled || voice.recording}>
        {voice.autoSpeak?<Volume2 size={15}/>:<VolumeX size={15}/>} <span>Read replies {voice.autoSpeak?'on':'off'}</span>
      </button>}
    </div>
    <div className="tg-voice-hint" role="status" aria-live="polite">{voice.error || voice.notice || hint}</div>
  </div>;
}

export function VoiceMic({ voice, disabled }) {
  return <button type="button" className={'tg-voice-mic '+(voice.recording?'recording':'')}
    aria-label={!voice.input?'Microphone unavailable':voice.recording?'Stop recording':'Start voice input'}
    title={!voice.input?'Voice input unavailable':voice.recording?'Stop recording':'Dictate a message'}
    aria-pressed={voice.recording}
    onClick={voice.toggleMic}
    disabled={!voice.input || disabled || ['finishing','transcribing'].includes(voice.phase)}>
    {!voice.input?<MicOff size={20}/>:voice.recording?<Square size={17}/>:<Mic size={20}/>}
  </button>;
}

export function ReplyAudio({ voice, turn, disabled }) {
  if (!voice.output || !turn.reply) return null;
  const playing = voice.speakingId === turn.id;
  return <button type="button" className="tg-voice-reply" aria-label={playing?'Stop reading reply':'Read reply aloud'} onClick={()=>voice.play(turn.id,turn.reply)} disabled={disabled || voice.recording}>
    {playing?<Square size={13}/>:<Volume2 size={16}/>} {playing?'Stop':'Read aloud'}
  </button>;
}
