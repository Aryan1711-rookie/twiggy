import unittest
from app.agent.voice_vocabulary import normalize_food_transcript, speech_prompt

class VoiceVocabularyTests(unittest.TestCase):
    def test_observed_variants(self):
        self.assertEqual(normalize_food_transcript("एक दावेली आउडर करना भाई मेरे दिये तेज़"), "एक Dabeli आउडर करना भाई मेरे दिये तेज़")
        self.assertEqual(normalize_food_transcript("एक धावेली चाहिए"), "एक Dabeli चाहिए")
        self.assertEqual(normalize_food_transcript("एक दाबेली चाहिए"), "एक Dabeli चाहिए")

    def test_preserve_constraints(self):
        self.assertEqual(normalize_food_transcript("दो दाबेली, बिना मूंगफली, 300 रुपये के अंदर"), "दो Dabeli, बिना मूंगफली, 300 रुपये के अंदर")
        self.assertEqual(normalize_food_transcript("दाबेली मत डालना"), "Dabeli मत डालना")
        self.assertEqual(normalize_food_transcript("नहीं"), "नहीं")

    def test_no_guessing(self):
        for text in ("दाबेलीवाला", "धावेलीबाजार", "अज्ञात खाना चाहिए", "yes", "confirm order"):
            self.assertEqual(normalize_food_transcript(text), text)

    def test_context_hints(self):
        self.assertIn("Dabeli", speech_prompt("en"))
        self.assertIn("दाबेली", speech_prompt("hi"))
        self.assertIn("Dabeli", speech_prompt("auto"))
        self.assertIn("दाबेली", speech_prompt("auto"))
