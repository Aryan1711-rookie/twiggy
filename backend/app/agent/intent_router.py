"""Conservative zero-tool routes for standalone informational requests.

Unknown, mixed and commerce requests MUST continue into the existing
agent. This router is never an authority for purchases or approvals.
"""
from dataclasses import dataclass
from enum import Enum
import re
import unicodedata

from app.config import settings


class Intent(str, Enum):
    GREETING = "greeting"
    IDENTITY = "identity"
    ARCHITECTURE = "architecture"
    MODEL = "model"
    CAPABILITIES = "capabilities"
    THANKS = "thanks"


@dataclass(frozen=True)
class RouteReply:
    intent: Intent
    language: str
    reply: str

    @property
    def preview_reset_note(self) -> str:
        return {
            "en": "Your previous preview is no longer pending; ask for a fresh preview before ordering.",
            "hinglish": "Pehla preview ab pending nahi hai. Order se pehle naya preview mangwa lijiye.",
            "hi": "पिछला प्रीव्यू अब लंबित नहीं है। ऑर्डर से पहले नया प्रीव्यू माँगें।",
        }[self.language]


def normalize(message: str) -> str:
    # Keep internal punctuation and all words so multiple requests cannot be
    # mistaken for one standalone question.
    value = unicodedata.normalize("NFKC", message).casefold()
    value = " ".join(value.split())
    return value.rstrip(" .!?।")


# Match the ENTIRE normalized message, never a substring. Deliberately
# recognize only high-confidence standalone informational questions.
PATTERNS = (
    (Intent.GREETING, "en", r"(?:hi|hello|hey|good morning|good evening)(?: genie)?"),
    (Intent.GREETING, "hinglish", r"(?:namaste|namaskar|hello bhai|hi bhai)"),
    (Intent.GREETING, "hi", r"(?:नमस्ते|नमस्कार)"),
    (Intent.IDENTITY, "en", r"(?:who are (?:you|u)|what are (?:you|u)|what is your name|tell me about yourself|introduce yourself)"),
    (Intent.IDENTITY, "hinglish", r"(?:bhai )?(?:tu kaun hai|tum kaun ho|aap kaun hain|tumhara naam kya hai|tu kon hai)"),
    (Intent.IDENTITY, "hi", r"(?:आप कौन हैं|तुम कौन हो|आपका नाम क्या है)"),
    (Intent.ARCHITECTURE, "en", r"(?:what architecture(?: has been used to make (?:you|u)| do you use)?|how (?:were|are) (?:you|u) (?:built|made)|what(?: is)? your (?:architecture|tech stack)|explain your (?:architecture|tech stack)|how do you work|what (?:tech stack|technology) (?:do you use|powers you))"),
    (Intent.ARCHITECTURE, "hinglish", r"(?:bhai )?(?:tum kaise bane ho|tu kaise bana hai|tumhari architecture kya hai|tumhara tech stack kya hai)"),
    (Intent.ARCHITECTURE, "hi", r"(?:आप कैसे बने हैं|आप कैसे काम करते हैं)"),
    (Intent.MODEL, "en", r"(?:which|what) (?:llm|ai model|model)(?: do you use| are you using| powers you| are you)?"),
    (Intent.MODEL, "hinglish", r"(?:bhai )?(?:kaun sa model use karte ho|tum kaunsa model use karte ho|kaunsa llm use karte ho)"),
    (Intent.MODEL, "hi", r"(?:आप कौन सा मॉडल इस्तेमाल करते हैं)"),
    (Intent.CAPABILITIES, "en", r"(?:what can (?:you|u) do(?: for me)?|how can you help(?: me)?|what are your capabilities|what do you do)"),
    (Intent.CAPABILITIES, "hinglish", r"(?:bhai )?(?:tu kya kya kar sakta hai|tu kya kar sakta hai|tum kya kar sakte ho|aap kya kar sakte hain)"),
    (Intent.CAPABILITIES, "hi", r"(?:आप क्या कर सकते हैं|तुम क्या कर सकते हो)"),
    (Intent.THANKS, "en", r"(?:thanks|thank you|thank you genie|thanks genie)"),
    (Intent.THANKS, "hinglish", r"(?:shukriya|dhanyavaad)"),
    (Intent.THANKS, "hi", r"(?:धन्यवाद|शुक्रिया)"),
)

PATTERNS = tuple((intent, language, re.compile(pattern)) for intent, language, pattern in PATTERNS)


def route_intent(message: str) -> tuple[Intent, str] | None:
    text = normalize(message)
    for intent, language, pattern in PATTERNS:
        if pattern.fullmatch(text):
            return intent, language
    return None


def model_description() -> str:
    primary = settings.groq_model
    fallback = tuple(dict.fromkeys(
        name.strip()
        for name in settings.groq_fallback_models.split(",")
        if name.strip() and name.strip() != primary
    ))
    if fallback:
        return f"Configured primary model: {primary}. Configured fallback models: {', '.join(fallback)}."
    return f"Configured primary model: {primary}. No fallback model is currently configured."


def build_identity_prompt() -> str:
    return (
        "You are Genie, Twiggy's food ordering assistant. "
        "Twiggy uses React/Vite, FastAPI, PostgreSQL, Groq inference, "
        "MCP over Streamable HTTP, JWT authentication, SSE chat streaming, "
        "and order-history-based preference memory. " + model_description() +
        " Never claim to know the active model for a response unless the application provides it. "
        "Do not invent architecture or model names. Understand English, Hindi and Hinglish, "
        "including unseen expressions. Keep tool arguments canonical and ask for clarification "
        "when safety-critical intent is unclear. For mixed informational and commerce requests, "
        "answer the informational portion and handle commerce using existing verified tools "
        "and approval logic. Redirect unrelated requests to food ordering."
    )


REPLIES = {
    "en": {
        Intent.GREETING: "Hi! I’m Genie. What are you craving today?",
        Intent.IDENTITY: "I’m Genie, Twiggy’s AI-powered food ordering assistant. I help you discover dishes, manage your cart and review orders before you confirm.",
        Intent.CAPABILITIES: "I can find food that matches your diet, allergies, budget and delivery preferences; update your cart; suggest favourites from order history; and track confirmed orders.",
        Intent.THANKS: "You’re welcome! Let me know if you need anything else.",
    },
    "hinglish": {
        Intent.GREETING: "Namaste! Aaj kya khane ka mann hai?",
        Intent.IDENTITY: "Main Genie hoon, Twiggy ka AI food ordering assistant. Main aapki preferences ke hisaab se khana dhoondhne aur order review karne mein madad karta hoon.",
        Intent.CAPABILITIES: "Main aapke budget, diet aur allergies ke hisaab se khana dhoondh sakta hoon, cart update kar sakta hoon, favourites suggest kar sakta hoon aur confirmed order track kar sakta hoon.",
        Intent.THANKS: "Koi baat nahi! Aur kuch chahiye toh bataiye.",
    },
    "hi": {
        Intent.GREETING: "नमस्ते! आज क्या खाने का मन है?",
        Intent.IDENTITY: "मैं Genie हूँ, Twiggy का AI फ़ूड ऑर्डरिंग असिस्टेंट। मैं खाना खोजने, कार्ट संभालने और ऑर्डर का प्रीव्यू दिखाने में मदद करता हूँ।",
        Intent.CAPABILITIES: "मैं आपके बजट, आहार और एलर्जी की पसंद के अनुसार खाना खोज सकता हूँ, कार्ट अपडेट कर सकता हूँ और पुष्टि किए गए ऑर्डर की स्थिति दिखा सकता हूँ।",
        Intent.THANKS: "आपका स्वागत है! और कुछ चाहिए तो बताइए।",
    },
}


def route_non_commerce(message: str) -> RouteReply | None:
    result = route_intent(message)
    if result is None:
        return None
    intent, language = result
    if intent == Intent.MODEL:
        reply = {
            "en": "My AI inference runs on Groq. ",
            "hinglish": "Meri AI inference Groq par chalti hai. ",
            "hi": "मेरी AI inference Groq पर चलती है। ",
        }[language] + model_description()
    elif intent == Intent.ARCHITECTURE:
        reply = {
            "en": "Genie uses a hybrid agentic architecture: React/Vite frontend, FastAPI backend, PostgreSQL, Groq inference, MCP over Streamable HTTP, JWT authentication, SSE chat streaming and order-history-based preference memory. ",
            "hinglish": "Genie hybrid agentic architecture par bana hai: React/Vite frontend, FastAPI backend, PostgreSQL, Groq inference, MCP Streamable HTTP, JWT authentication, SSE chat streaming aur order-history memory. ",
            "hi": "Genie का आर्किटेक्चर React/Vite, FastAPI, PostgreSQL, Groq, MCP Streamable HTTP, JWT, SSE चैट स्ट्रीमिंग और ऑर्डर-हिस्ट्री मेमोरी पर आधारित है। ",
        }[language] + model_description()
    else:
        reply = REPLIES[language][intent]
    return RouteReply(intent, language, reply)
