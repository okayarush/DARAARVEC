"""Citizen-voice anchor bank (v3 multi-prototype scoring).

The PRD §5.1 anchors describe failures in engineering terms ("oxidation", "sheared rivets"). Citizens
describe what they SEE, HEAR or FEEL ("rust streaks under the new paint", "the middle has dropped").
This bank adds short symptom phrases per failure mode, in the languages the portal receives, and
splits the single routine anchor N0 into sub-types (litter, lights, queues, praise…) so each routine
complaint can match its own nearest kind of "ordinary".

Provenance: written from general bridge-inspection knowledge (visible symptoms of corrosion, joint
fatigue, dead-load sag, crowd resonance and scour) — not copied from the labelled validation set.
Every phrase is embedded with the same Param 2 model; nothing here is generated at run time.
"""
from __future__ import annotations

# ---------------------------------------------------------------- failure symptoms (citizen voice)
SYMPTOMS: dict[str, list[str]] = {
    "F1": [  # Cable corrosion & fracture
        "rust streaks running down from the main cable",
        "orange rust stains showing through the fresh paint on the wire rope",
        "some thin wires of the big cable have snapped and are sticking out",
        "rust powder falls on the walkway from the cables above",
        "the cable looks swollen and flaky where the paint is cracking",
        "पुल की मोटी रस्सी पर जंग लगी है, कुछ तार टूटकर बाहर निकल आए हैं",
        "नए रंग के नीचे से जंग के भूरे दाग दिख रहे हैं",
        "पुलाच्या मुख्य दोरखंडाला गंज चढलाय, काही तारा तुटून बाहेर आल्यात",
        "પુલના મુખ્ય દોરડા પર કાટ લાગી ગયો છે, થોડા તાર તૂટી ગયા છે",
        "bridge ki main rassi pe jung lag gaya hai, kuch taar toot ke latak rahe hain",
        "பாலத்தின் கம்பியில் துரு பிடித்து சில கம்பிகள் அறுந்துள்ளன",
        "সেতুর মোটা তারে মরচে ধরেছে, কয়েকটা তার ছিঁড়ে বেরিয়ে আছে",
    ],
    "F2": [  # Joint & suspender fatigue
        "loud clanking sound from the joints when people walk",
        "the hanger rods rattle and one bolt has fallen out",
        "fresh welding marks joining old rusty rods to new ones",
        "the gap at the joint is getting wider every week",
        "metal screeching where the hangers meet the deck",
        "जोड़ों से खट-खट की आवाज़ आती है, एक नट-बोल्ट गिर गया है",
        "पुराने लोहे पर नया लोहा जल्दबाज़ी में वेल्ड किया गया है",
        "सांध्यांमधून कर्रकर्र आवाज येतो, एक बोल्ट निखळून पडलाय",
        "સાંધામાંથી ખટખટ અવાજ આવે છે, એક બોલ્ટ નીકળી ગયો છે",
        "joints se khat khat awaaz aati hai, ek bolt nikal ke gir gaya",
        "இணைப்புகளில் இருந்து கடகட சத்தம் வருகிறது, ஒரு போல்ட் விழுந்துவிட்டது",
        "জোড়ের জায়গা থেকে ঘটাং ঘটাং শব্দ হয়, একটা বল্টু খুলে পড়ে গেছে",
    ],
    "F3": [  # Excessive dead load / sag
        "the middle of the bridge has dropped lower than before",
        "walking towards the centre of the bridge feels like going downhill",
        "boats have less room under the bridge now, it has come down",
        "heavy metal sheets were laid on the deck and the span now sags",
        "rainwater now collects in the middle of the bridge deck",
        "पुल का बीच वाला हिस्सा पहले से नीचे झुक गया है",
        "भारी लोहे की चादरें बिछाने के बाद पुल बीच में बैठ गया है",
        "पुलाचा मधला भाग आधीपेक्षा खाली आलाय",
        "પુલનો વચ્ચેનો ભાગ પહેલાં કરતાં નીચે નમી ગયો છે",
        "bridge beech mein neeche baith gaya hai, pehle aisa nahi tha",
        "பாலத்தின் நடுப்பகுதி முன்பை விட கீழே இறங்கியுள்ளது",
        "সেতুর মাঝখানটা আগের চেয়ে নিচে নেমে গেছে",
    ],
    "F4": [  # Overloading & resonance
        "the bridge swings from side to side when the evening crowd comes",
        "hanging lights and decorations sway with people's footsteps",
        "the deck bounces up and down when a group walks in step",
        "far too many people are let on at once, there is no limit",
        "children jumping make the whole bridge rock",
        "शाम को भीड़ बढ़ते ही पुल झूलने लगता है",
        "लोगों के चलने से पुल ऊपर-नीचे उछलता है, सीमा से ज़्यादा लोग चढ़ा दिए",
        "संध्याकाळी गर्दी झाली की पूल हलायला लागतो",
        "સાંજે ભીડ વધે ત્યારે પુલ ઝૂલવા લાગે છે",
        "itni bheed hai ki pul hilne lagta hai, koi limit nahi",
        "மாலையில் கூட்டம் அதிகமானதும் பாலம் ஆடுகிறது",
        "সন্ধ্যায় ভিড় বাড়লে সেতুটা দুলতে থাকে",
    ],
    "F5": [  # Foundation & pier scour
        "river water has washed away the soil around the pillar base",
        "cracks at the bottom of the pillar are getting wider",
        "pieces of concrete are falling off the pier and iron rods are showing",
        "the riverbank next to the bridge foot is caving in",
        "after the flood the pillar foundation is exposed",
        "खंभे की नींव के आसपास की मिट्टी पानी में बह गई है",
        "खंभे के नीचे कंक्रीट टूटकर सरिया दिख रहा है",
        "खांबाच्या पायाभोवतीची माती नदीने वाहून नेली आहे",
        "થાંભલાના પાયા પાસેની માટી નદીમાં ધોવાઈ ગઈ છે",
        "pillar ke neeche ki mitti beh gayi hai, crack bade ho rahe hain",
        "தூணின் அடிப்பகுதியைச் சுற்றியுள்ள மண் ஆற்றில் அடித்துச் செல்லப்பட்டுள்ளது",
        "খুঁটির গোড়ার মাটি নদীতে ধুয়ে গেছে",
    ],
}

# ---------------------------------------------------------------- routine sub-types (split N0)
ROUTINE: dict[str, list[str]] = {
    "litter": ["garbage and plastic thrown near the bridge entrance", "पुल के पास कचरा फैला है, सफ़ाई करवाइए",
               "પુલ પાસે કચરો પડ્યો છે, સફાઈ કરાવો"],
    "lights": ["the streetlight on the approach road is not working", "पुल के रास्ते की बत्ती खराब है",
               "रस्त्यावरचा दिवा बंद आहे"],
    "paint": ["paint is peeling off the entrance gate, please repaint it", "प्रवेशद्वाराचा रंग उडालाय, नवा रंग द्या",
              "gate ka rang utar gaya hai, naya paint karwao"],
    "queue": ["long ticket queue and the counter staff are rude", "टिकट की लाइन बहुत लंबी है, कर्मचारी बदतमीज़ी करते हैं"],
    "traffic": ["vehicles parked badly and blocking the road near the bridge", "पुल के पास गाड़ियाँ गलत खड़ी रहती हैं"],
    "animals": ["stray cattle sitting in the middle of the road", "रास्ते में आवारा गायें बैठी रहती हैं"],
    "amenities": ["no drinking water or toilets near the bridge", "पुल के पास पीने का पानी और शौचालय नहीं है"],
    "vendors": ["too many hawkers and loud music near the bridge", "पुल के पास फेरीवाले और तेज़ गाना बहुत है"],
    "praise": ["I love walking on this bridge with my family in the evening",
               "the view from the bridge is beautiful, please add more benches",
               "यह पुल हमारे शहर की शान है, शाम को घूमने में बहुत मज़ा आता है"],
}


# ---------------------------------------------------------------- build / load (lens space)
import json as _json
import os as _os

BANK_PATH = "data/anchor_bank_lens.npz"
BANK_META_PATH = "data/anchor_bank_lens_meta.json"
EXAMPLE_SPLIT = "calib"          # labelled examples come from the calib split ONLY — test stays held out


def build_bank(force: bool = False) -> str:
    """Embed every phrase with Param 2, move it into lens space, and save the bank. Returns the path."""
    import numpy as np
    import pandas as pd
    from daraarvec.anchors import ANCHOR_TEXTS, anchor_phrases
    from daraarvec.config import ANCHOR_IDS, CLASS_STRUCTURAL, FAILURE_IDS
    from daraarvec.embed import embed_texts
    from daraarvec.lens import load_lens

    if _os.path.exists(BANK_PATH) and not force:
        return BANK_PATH
    lens = load_lens()
    L = lambda t: lens.transform(embed_texts(list(t)), list(t)).astype(np.float32)
    unit = lambda v: (v / np.linalg.norm(v)).astype(np.float32)
    phr_txt = {a: [ANCHOR_TEXTS[a]] + anchor_phrases(ANCHOR_TEXTS[a]) + SYMPTOMS[a] for a in FAILURE_IDS}
    phr = {a: L(phr_txt[a]) for a in FAILURE_IDS}
    routine = np.stack([unit(L(v).mean(axis=0)) for v in ROUTINE.values()])
    v = pd.read_csv("data/validation_labeled.csv", dtype=str, keep_default_na=False)
    v = v[v["split"] == EXAMPLE_SPLIT]
    ex = L(v["raw_text"].tolist())
    np.savez(BANK_PATH, **{f"phr_{a}": phr[a] for a in FAILURE_IDS}, routine=routine, examples=ex,
             example_structural=(v["gold_label"] == CLASS_STRUCTURAL).values,
             example_ids=np.array(v["token_id"].tolist()),
             example_groups=np.array(incident_groups(v)))
    with open(BANK_META_PATH, "w", encoding="utf-8") as fh:
        _json.dump({"space": "lens", "phrases": phr_txt, "routine_subtypes": ROUTINE,
                    "examples": {"source": "data/validation_labeled.csv", "split": EXAMPLE_SPLIT, "n": int(len(v))},
                    "anchor_ids": list(ANCHOR_IDS)}, fh, ensure_ascii=False, indent=1)
    return BANK_PATH


def load_bank(alpha: float = 0.0, k: int | None = None):
    """Bank for daraarvec.scoring (None if not built)."""
    import numpy as np
    from daraarvec.config import FAILURE_IDS, KNN_K
    from daraarvec.scoring import Bank
    if not _os.path.exists(BANK_PATH):
        return None
    z = np.load(BANK_PATH, allow_pickle=False)
    f = lambda a: z[a].astype(np.float64)
    return Bank(phrases=tuple(f(f"phr_{a}") for a in FAILURE_IDS), routine=f("routine"), examples=f("examples"),
                example_structural=z["example_structural"].astype(bool),
                example_groups=z["example_groups"].astype(str) if "example_groups" in z.files else None,
                alpha=float(alpha), k=int(k or KNN_K))


def incident_groups(df) -> list[str]:
    """Each labelled row's incident: its duplicate_group if it has one, else its own token id."""
    return [g if g else t for g, t in zip(df["duplicate_group"].fillna("").tolist(), df["token_id"].tolist())]


def bank_for_calibration(cal: dict):
    """The bank the active calibration asks for: scorer v3 in lens space, else None (v2 behaviour)."""
    if cal.get("scorer") != "v3" or cal.get("space") != "lens":
        return None
    return load_bank(cal.get("alpha", 0.0), cal.get("knn_k"))


if __name__ == "__main__":
    import sys
    print(build_bank(force="--force" in sys.argv))
