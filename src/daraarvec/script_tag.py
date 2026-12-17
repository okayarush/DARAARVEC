"""Deterministic Unicode-range script tagging (PRD §5.2 step 1). Zero model calls."""
from __future__ import annotations

import re
import unicodedata

SCRIPTS = ("Devanagari", "Gujarati", "Bengali", "Gurmukhi", "Oriya", "Tamil", "Telugu",
           "Kannada", "Malayalam", "Arabic", "Ol_Chiki", "Meetei_Mayek", "Latin", "Mixed", "Unknown")

_RANGES: tuple[tuple[int, int, str], ...] = (
    (0x0041, 0x005A, "Latin"), (0x0061, 0x007A, "Latin"), (0x00C0, 0x024F, "Latin"),
    (0x1E00, 0x1EFF, "Latin"),
    (0x0600, 0x06FF, "Arabic"), (0x0750, 0x077F, "Arabic"), (0x08A0, 0x08FF, "Arabic"),
    (0xFB50, 0xFDFF, "Arabic"), (0xFE70, 0xFEFF, "Arabic"),
    (0x0900, 0x097F, "Devanagari"), (0xA8E0, 0xA8FF, "Devanagari"), (0x1CD0, 0x1CFF, "Devanagari"),
    (0x0980, 0x09FF, "Bengali"),
    (0x0A00, 0x0A7F, "Gurmukhi"),
    (0x0A80, 0x0AFF, "Gujarati"),
    (0x0B00, 0x0B7F, "Oriya"),
    (0x0B80, 0x0BFF, "Tamil"),
    (0x0C00, 0x0C7F, "Telugu"),
    (0x0C80, 0x0CFF, "Kannada"),
    (0x0D00, 0x0D7F, "Malayalam"),
    (0x1C50, 0x1C7F, "Ol_Chiki"),
    (0xABC0, 0xABFF, "Meetei_Mayek"), (0xAAE0, 0xAAFF, "Meetei_Mayek"),
)

DOMINANCE = 0.80

# Romanized Hindi / Gujarati / Marathi function words. Chosen to avoid common English words.
HINGLISH_STOPWORDS = frozenset("""
hai hain tha thi nahi nahin nhi mein mai ka ki ke ko se par pe aur bhi kya kyun kyon kaise kab
raha rahi rahe gaya gayi gaye hua hui hue wala wali wale yeh woh bahut abhi bhai ji kuch sab
hota hoti hote jata jati jate karo karna kar diya dena lagta lagti
che chhe nathi ane pan chhu hatu hati thayu thai
aahe ahe aahet ani nahi kay zala jhala hoti kela keli ahet
""".split())

_WORD = re.compile(r"[a-z]+")


def _script_of(ch: str) -> str | None:
    """Script for a letter/mark char; None if not a letter or mark."""
    cat = unicodedata.category(ch)
    if not (cat.startswith("L") or cat.startswith("M")):
        return None
    cp = ord(ch)
    for lo, hi, name in _RANGES:
        if lo <= cp <= hi:
            return name
    return "Unknown"


def script_profile(text: str) -> dict[str, float]:
    """Fraction of letter chars (incl. combining vowel signs) per script; digits/punct/space ignored."""
    counts: dict[str, int] = {}
    for ch in text or "":
        s = _script_of(ch)
        if s is not None:
            counts[s] = counts.get(s, 0) + 1
    total = sum(counts.values())
    return {s: c / total for s, c in counts.items()} if total else {}


def tag_script(text: str) -> str:
    prof = script_profile(text)
    if not prof:
        return "Unknown"
    s, frac = max(prof.items(), key=lambda kv: kv[1])
    return s if frac >= DOMINANCE else "Mixed"


def latin_variant(text: str) -> str:
    """'Hinglish' if ≥2 romanized-Indic stopword hits, else 'English'; '' for non-Latin text."""
    if tag_script(text) != "Latin":
        return ""
    hits = sum(1 for w in _WORD.findall(text.lower()) if w in HINGLISH_STOPWORDS)
    return "Hinglish" if hits >= 2 else "English"
