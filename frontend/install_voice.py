"""Install voice controls without replacing the user's existing App.jsx.

Works for the original polling app and the previously delivered G3 SSE app.
Run from frontend: python install_voice.py
"""
from pathlib import Path
import sys


def integrate(source: str) -> str:
    if "from './useVoice.js'" in source:
        if "const voice=useVoice(" in source and "<VoiceMic " in source and "voice.speakFinal(" in source:
            return source
        raise ValueError("A partial voice integration already exists; review App.jsx manually.")
    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"Expected one App.jsx integration point: {old[:100]}")
        source = source.replace(old, new, 1)
    replace("import { useAppNavigate } from './navigation.js';",
            """import { useAppNavigate } from './navigation.js';
import { useLocation } from 'react-router-dom';
import { resolvePage } from './routes.js';
import { useVoice } from './useVoice.js';
import { mergeDraft } from './voice.mjs';
import { VoiceSettings, VoiceMic, ReplyAudio } from './VoiceControls.jsx';""")
    replace("  const handleError=useCallback(err=>",
            """  const location=useLocation();
  const draftRef=useRef(draft);
  draftRef.current=draft;
  const appendVoiceDraft=useCallback(text=>{
    const merged=mergeDraft(draftRef.current,text);
    if(merged===null)return false;
    draftRef.current=merged;
    setDraft(merged);
    composer.current?.focus();
    return true;
  },[]);
  const voice=useVoice({active:page==='genie'&&resolvePage(location.pathname)==='genie',onTranscript:appendVoiceDraft});
  const handleError=useCallback(err=>""")
    replace("    lock.current=true;setBusy(true);", "    voice.stopAll();\n    lock.current=true;setBusy(true);")
    replace("    const ac=new AbortController();controller.current=ac;",
            "    const ac=new AbortController();controller.current=ac;\n    let completedReply=null;")
    replace("      if(event==='final')applyFinal(data);",
            "      if(event==='final'){applyFinal(data);completedReply=data.reply;}")
    replace("    });}catch(err){if(!mounted.current)return;if(!handleError(err)){",
            "    });if(completedReply&&mounted.current)voice.speakFinal(id,completedReply);}catch(err){if(!mounted.current)return;if(!handleError(err)){")
    replace("async function edit(body){if(lock.current)return;lock.current=true;",
            "async function edit(body){if(lock.current)return;voice.stopAll();lock.current=true;")
    replace("return;lock.current=true;setEditing(true);try{", "return;voice.stopAll();lock.current=true;setEditing(true);try{")
    replace("function newChat(){if(lock.current)return;", "function newChat(){if(lock.current)return;voice.stopAll();")
    replace("function selectPrompt(message){setDraft(message);", "function selectPrompt(message){voice.stopAll();setDraft(message);")
    replace("const engageGenie=message=>{if(lock.current)return;setDraft(message);",
            "const engageGenie=message=>{if(lock.current)return;voice.stopAll();setDraft(message);")
    replace("{t.reply&&<div className=\"reply\">{t.reply}</div>}",
            "{t.reply&&<><div className=\"reply\">{t.reply}</div><ReplyAudio voice={voice} turn={t} disabled={isLocked}/></>}")
    replace('<div className="composer-area"><form className="composer" onSubmit={e=>{e.preventDefault();send(draft);}}>',
            '<div className="composer-area"><VoiceSettings voice={voice} disabled={isLocked}/><form className="composer" onSubmit={e=>{e.preventDefault();if(!voice.recording)send(draft);}}>')
    replace("e.preventDefault();send(draft);}}}/>{busy?",
            "e.preventDefault();if(!voice.recording)send(draft);}}}/><VoiceMic voice={voice} disabled={isLocked}/>{busy?")
    replace("disabled={!draft.trim()||editing} aria-label=\"Send message\"",
            "disabled={!draft.trim()||editing||voice.recording} aria-label=\"Send message\"")
    return source


def main():
    app = Path(__file__).resolve().parent / "src" / "App.jsx"
    source = app.read_text(encoding="utf-8-sig")
    try:
        updated = integrate(source)
    except ValueError as error:
        print(f"Voice integration stopped without modifying App.jsx: {error}", file=sys.stderr)
        return 1
    if updated == source:
        print("Voice controls are already installed.")
        return 0
    temp = app.with_suffix(".jsx.voice-tmp")
    temp.write_text(updated, encoding="utf-8")
    temp.replace(app)
    print(f"Voice controls installed in {app}. Start Vite with npm run dev.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
