"""Small, auditable speech vocabulary. No model call and no fuzzy guessing."""
import re

# Curated from Twiggy's actual food catalogue, not restaurant descriptions.
# Keep these short: Whisper's prompt budget is 224 tokens.
_EN = (
    "Twiggy Indian food: Dabeli, Bhel Puri, Pani Puri, Vada Pav, Pav Bhaji, "
    "Masala Dosa, Idli Sambar, Aloo Paratha, Chole Bhature, Kadai Paneer, "
    "Dal Makhani, Paneer Biryani, Chicken Biryani, Khichdi, Gulab Jamun."
)
_HI = (
    "ट्विगी, भारतीय खाना, दाबेली, भेल पूरी, पानी पूरी, वड़ा पाव, पाव भाजी, "
    "मसाला डोसा, इडली सांभर, आलू पराठा, छोले भटूरे, कड़ाही पनीर, बिरयानी, खिचड़ी।"
)


def speech_prompt(language: str) -> str:
    # Unknown language can be Hindi, English, or code-switched speech.
    return {"hi": _HI, "en": _EN}.get(language, "Twiggy: Dabeli, Bhel Puri, Pani Puri, Masala Dosa, Biryani. " + _HI)


# Only observed variants of a known dish; not general phonetic replacement.
# Do not replace substrings of names. Never modify diet, allergen, budget,
# negation, quantity, timing or order-confirmation words.
_ALIASES = {
    "दावेली": "Dabeli",
    "धावेली": "Dabeli",
    "दाबेली": "Dabeli",
}
_ALIAS_PATTERN = re.compile(
    r"(?<![\w\u0900-\u097F])(?:" + "|".join(map(re.escape, _ALIASES)) + r")(?![\w\u0900-\u097F])"
)


def normalize_food_transcript(text: str) -> str:
    return _ALIAS_PATTERN.sub(lambda match: _ALIASES[match.group()], text)
