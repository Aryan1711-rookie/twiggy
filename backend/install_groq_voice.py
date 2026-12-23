from pathlib import Path
p=Path(__file__).resolve().parent / "app" / "main.py"
s=p.read_text(encoding="utf-8-sig")
old="from app.api.local_voice import router as local_voice_router\napp.include_router(local_voice_router)"
new="from app.api.groq_voice import router as groq_voice_router\napp.include_router(groq_voice_router)"
if new in s:
    print("Groq voice router already installed.")
elif "local_voice_router" in s and old not in s:
    raise SystemExit("Found a custom local voice router. Remove its registration first; no changes made.")
else:
    if old in s:
        s=s.replace(old,new)
    else:
        anchor='app.mount("/", mcp_http_app)'
        if s.count(anchor)!=1:
            raise SystemExit("MCP mount not found; no changes made.")
        s=s.replace(anchor,new+"\n\n"+anchor)
    tmp=p.with_suffix(".py.voice-tmp")
    tmp.write_text(s,encoding="utf-8")
    tmp.replace(p)
    print("Groq transcription route installed before MCP mount.")
