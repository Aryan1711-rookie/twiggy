from pathlib import Path
p = Path(__file__).resolve().parent / "src" / "App.jsx"
s = p.read_text(encoding="utf-8-sig")
before = "onTranscript:appendVoiceDraft});"
after = "onTranscript:appendVoiceDraft,token});"
if after in s:
    print("Voice authentication already installed.")
elif s.count(before) != 1:
    raise SystemExit("Could not locate the existing useVoice call. No changes made.")
else:
    tmp = p.with_suffix(".jsx.voice-tmp")
    tmp.write_text(s.replace(before, after), encoding="utf-8")
    tmp.replace(p)
    print("Voice authentication installed.")
