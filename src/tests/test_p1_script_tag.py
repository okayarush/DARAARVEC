import pytest

from daraarvec.script_tag import SCRIPTS, latin_variant, script_profile, tag_script


@pytest.mark.parametrize("text,expected", [
    ("પુલના કેબલમાં કાટ લાગ્યો છે", "Gujarati"),
    ("पुलाचे जॉईंट्स वेल्डिंग केलेल्या जागी हलत आहेत आणि विचित्र आवाज येतोय", "Devanagari"),  # Marathi
    ("पुल की तारों में जंग लगी है", "Devanagari"),                                           # Hindi
    ("দেয়ালে ফাটল", "Bengali"),
    ("பாலத்தில் விரிசல் உள்ளது", "Tamil"),
    ("پل کی تاروں میں زنگ لگا ہے", "Arabic"),                                                 # Urdu
    ("wall has a fracture", "Latin"),
    ("deewar mein crack hai", "Latin"),
    ("पुल पर crack दिख रहा है, bridge is unsafe now", "Mixed"),
    ("12345 - 678", "Unknown"),
    ("", "Unknown"),
])
def test_tag_script(text, expected):
    assert tag_script(text) == expected
    assert expected in SCRIPTS


@pytest.mark.parametrize("text,expected", [
    ("wall has a fracture", "English"),
    ("the new paint on the bridge is peeling and the ticket queue is too long", "English"),
    ("deewar mein crack hai", "Hinglish"),
    ("pul bahut hil raha hai", "Hinglish"),
    ("pul ma tirad che ane kaat lagyo che", "Hinglish"),   # romanized Gujarati
    ("पुल की तारों में जंग लगी है", ""),
    ("12345", ""),
])
def test_latin_variant(text, expected):
    assert latin_variant(text) == expected


def test_profile_ignores_digits_punct_space():
    p = script_profile("ab 12 !! क")
    assert set(p) == {"Latin", "Devanagari"}
    assert abs(p["Latin"] - 2 / 3) < 1e-9 and abs(sum(p.values()) - 1) < 1e-9
    assert script_profile("123 ...") == {}
