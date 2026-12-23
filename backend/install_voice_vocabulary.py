"""Install speech vocabulary and quantity guidance without replacing Genie."""
from pathlib import Path

root = Path(__file__).resolve().parent
voice = root / "app" / "api" / "groq_voice.py"
agent = root / "app" / "agent" / "genie.py"

voice_text = voice.read_text(encoding="utf-8-sig")
agent_text = agent.read_text(encoding="utf-8-sig")
voice_import = "from app.agent.voice_vocabulary import speech_prompt, normalize_food_transcript"
voice_prompt = "            prompt=speech_prompt(language),"
voice_result = "    return normalize_food_transcript(result.text.strip())"
quantity_note = (
    "SYSTEM_PROMPT += \"\\nMULTILINGUAL QUANTITY: Treat a clearly specified Hindi or Hinglish quantity as a real quantity, "
    "including एक/ek = 1, दो/do = 2, तीन/teen = 3, चार/chaar = 4. "
    "Do not ask for quantity again if it is already clear. A named dish explicitly requested for one person or "
    "without a quantity normally means one serving, unless context is ambiguous. "
    "Use canonical catalogue dish names for searches, regardless of the script of the user request. "
    "Never infer changes to allergen, diet, budget or approval constraints.\\n\""
)

# Check all expected anchors before changing either file.
if voice_import not in voice_text:
    anchor = "from app.dependencies import get_current_user"
    prompt_anchor = '            response_format="json",'
    result_anchor = "    return result.text.strip()"
    if any(voice_text.count(a) != 1 for a in (anchor, prompt_anchor, result_anchor)):
        raise SystemExit("Voice endpoint differs from expected version. No changes made.")
    voice_text = voice_text.replace(anchor, anchor + "\n" + voice_import)
    voice_text = voice_text.replace(prompt_anchor, voice_prompt + "\n" + prompt_anchor)
    voice_text = voice_text.replace(result_anchor, voice_result)

if quantity_note not in agent_text:
    anchor = 'SYSTEM_PROMPT += "\\n" + IDENTITY_PROMPT'
    if agent_text.count(anchor) != 1:
        raise SystemExit("Genie prompt differs from expected version. No changes made.")
    agent_text = agent_text.replace(anchor, anchor + "\n" + quantity_note)

# The earlier Groq voice patch included an SDK assertion. Update that exact
# expectation when present so the full test suite still reflects the API call.
changes = [(voice, voice_text), (agent, agent_text)]
sdk_test = root / "tests" / "test_groq_voice.py"
if sdk_test.exists():
    text = sdk_test.read_text(encoding="utf-8-sig")
    old = 'response_format="json",temperature=0,'
    new = 'response_format="json",temperature=0,prompt=voice.speech_prompt("auto"),'
    if new not in text and text.count(old) == 1:
        changes.append((sdk_test, text.replace(old, new)))

for path, content in changes:
    tmp = path.with_suffix(".py.vocab-tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)
print("Groq vocabulary and multilingual quantity guidance installed.")
