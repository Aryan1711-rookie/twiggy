"""Typed cart-clear approval, independent from order placement approval."""
from dataclasses import dataclass
import re
import time
import unicodedata


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split()).rstrip(" .!?।")


CLEAR_PATTERNS = {
    "en": re.compile(r"(?:please )?(?:(?:clear|empty)(?: my| the| current| my current)? cart|remove all items from (?:my|the) cart)(?: please)?"),
    "hinglish": re.compile(
        r"(?:bhai |please )?(?:(?:mera |mere |meri )?cart (?:ko )?(?:clear|khali|khaali|empty) (?:kar ?do|kardo|kijiye)|"
        r"(?:mera |mere |meri )?cart se (?:saara|sara|saare|sare|sab|sabhi) items? (?:hata|hta|nikal|nikaal|remove) (?:do|dijiye|kar ?do)|"
        r"(?:mera |mere )?(?:pura|poora|sara|saara) cart (?:clear|khali|khaali) (?:kar ?do|kardo))(?: please)?"
    ),
    "hi": re.compile(r"(?:मेरा |मेरे )?कार्ट (?:को )?खाली (?:कर दो|कर दीजिए)|(?:मेरे |मेरा )?कार्ट से (?:सभी|सारे) आइटम हटा (?:दो|दीजिए)"),
}


def clear_language(message):
    text = normalize(message)
    for language, pattern in CLEAR_PATTERNS.items():
        if pattern.fullmatch(text):
            return language
    return None


def explicit_clear_confirmation(text):
    text = normalize(text)
    return any(text == item for item in (
        "yes clear my cart", "yes, clear my cart", "confirm clear cart",
        "haan cart khali kar do", "haan, cart khali kar do",
        "haan cart clear kar do", "haan, cart clear kar do",
        "हाँ कार्ट खाली कर दो", "हाँ, कार्ट खाली कर दो"
    ))


CLEAR_YES = {"yes", "yes please", "haan", "han", "ha", "haa", "हाँ", "हां", "haan ji", "हाँ जी", "yeah", "yup", "yupp"}
CLEAR_NO = {"no", "no thanks", "not now", "nahi", "nahin", "nhi", "नहीं", "rehne do", "mat karo", "मत करो", "cancel"}


@dataclass(frozen=True)
class PendingCartClear:
    cart_id: str
    version: int
    expires_at: float
    language: str
    require_explicit: bool = False

    @classmethod
    def for_cart(cls, cart, language, *, require_explicit=False):
        return cls(str(cart["cart_id"]), cart["version"], time.monotonic() + 120, language, require_explicit)

    def matches(self, cart):
        return str(cart["cart_id"]) == self.cart_id and cart["version"] == self.version

    def arguments(self):
        return {
            "operation": "clear",
            "expected_cart_id": self.cart_id,
            "expected_cart_version": self.version,
        }


PHRASES = {
    "en": {
        "prompt": "Remove all {count} items from your cart (total ₹{total})? Reply yes or no. This will not place an order.",
        "explicit": "Did you mean to remove all {count} items from your cart (total ₹{total})? To confirm, type 'yes, clear my cart'.",
        "success": "Your cart has been cleared. No order was placed.",
        "rejected": "Okay, I haven't cleared your cart or placed an order.",
        "stale": "The clear-cart confirmation expired or your cart changed. Nothing was cleared. Request a fresh confirmation.",
        "empty": "Your cart is already empty.",
    },
    "hinglish": {
        "prompt": "Aapke cart ke saare {count} items (total ₹{total}) hata doon? Haan ya nahi boliye. Koi order place nahi hoga.",
        "explicit": "Kya aap cart ke saare {count} items (total ₹{total}) hatana chahte hain? Confirm karne ke liye 'haan, cart khali kar do' likhiye.",
        "success": "Aapka cart khaali ho gaya. Koi order place nahi hua.",
        "rejected": "Theek hai, maine cart clear nahi kiya aur koi order place nahi hua.",
        "stale": "Cart badal gaya hai ya confirmation expire ho gayi. Kuch clear nahi hua. Dobara cart clear karne ko kahiye.",
        "empty": "Aapka cart pehle se khaali hai.",
    },
    "hi": {
        "prompt": "कार्ट के सभी {count} आइटम (कुल ₹{total}) हटा दूँ? हाँ या नहीं लिखें। कोई ऑर्डर नहीं किया जाएगा।",
        "explicit": "क्या आप सभी {count} आइटम (कुल ₹{total}) हटाना चाहते हैं? पुष्टि के लिए 'हाँ, कार्ट खाली कर दो' लिखें।",
        "success": "आपका कार्ट खाली हो गया है। कोई ऑर्डर नहीं किया गया।",
        "rejected": "ठीक है, कार्ट खाली नहीं किया गया और कोई ऑर्डर नहीं हुआ।",
        "stale": "कार्ट बदल गया या पुष्टि समाप्त हो गई। कुछ नहीं हटाया गया। फिर से अनुरोध करें।",
        "empty": "आपका कार्ट पहले से खाली है।",
    },
}


def clear_message(language, key, cart=None):
    cart = cart or {}
    return PHRASES.get(language, PHRASES["en"])[key].format(
        count=sum(item["quantity"] for item in cart.get("items", [])),
        total=cart.get("total_amount", 0),
    )


def split_info_order(message, route_non_commerce):
    """Extract only a standalone informational prefix + explicit order clause."""
    match = re.fullmatch(r"(.+?[.!?।])\s+also\s+(order\s+.+)", message.strip(), flags=re.I)
    if not match:
        return None, message
    info = route_non_commerce(match.group(1))
    if info is None:
        return None, message
    return info.reply, match.group(2)


def requested_quantity(message):
    """High-confidence quantity edits; never guess a dish reference."""
    text = normalize(message)
    if text in {"double it", "double the quantity", "double kar do", "double kardo"}:
        return "double"
    match = re.fullmatch(r"(?:make it |change (?:it|the quantity) to )(\d+|one|two|three|four|five)", text)
    if not match:
        match = re.fullmatch(r"(\d+|ek|do|teen|char|chaar|paanch) (?:kar ?do|kardo)", text)
    if not match:
        return None
    number = match.group(1)
    numbers = {"one":1,"two":2,"three":3,"four":4,"five":5,"ek":1,"do":2,"teen":3,"char":4,"chaar":4,"paanch":5}
    return numbers[number] if number in numbers else int(number)
