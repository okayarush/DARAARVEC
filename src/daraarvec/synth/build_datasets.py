"""Phase 4 — deterministic builder for the SYNTHETIC Morbi dataset.

Every text below is fictional and hand-authored for this demo (not generated at runtime,
not scraped, not real portal records). Token IDs are fake. Run:

    python -m daraarvec.synth.build_datasets

to regenerate byte-identical files under data/.
"""
from __future__ import annotations

import csv
import io
import json
import random
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from daraarvec.config import CLASS_ROUTINE, CLASS_STRUCTURAL

SEED = 20221030
IST = timezone(timedelta(hours=5, minutes=30))
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

GRIEVANCE_COLS = ["token_id", "timestamp", "asset_id", "ward_or_location", "raw_text", "declared_department"]
LABEL_COLS = ["gold_label", "gold_failure_mode", "language", "tier", "duplicate_group", "split"]
REPLAY_EXTRA = ["gold_failure_mode", "language", "duplicate_group"]

EXPORT_CSV = "aaple_sarkar_morbi_export.csv"
EXPORT_LABELS = "aaple_sarkar_morbi_export.labels.csv"
VALIDATION_CSV = "validation_labeled.csv"
REPLAY_JSONL = "morbi_replay.jsonl"
PRESETS_JSON = "presets.json"
README_MD = "README_SYNTHETIC.md"

ASSETS = {
    "J": "MORBI_JHULTO_PUL",
    "M": "MORBI_MANI_MANDIR_ROAD",
    "N": "MORBI_NAGAR_PALIKA_BLDG",
    "R": "MORBI_RIVERFRONT_WALK",
}
WARDS = {
    "J": ("Machchhu Riverfront, Morbi", "Darbargadh side, Morbi", "Bridge approach, Ward 4, Morbi"),
    "M": ("Mani Mandir Road, Morbi", "Ward 3, Morbi"),
    "N": ("Nagar Palika Office, Morbi",),
    "R": ("Riverfront Walk, Morbi", "Machchhu Ghat, Morbi"),
}
DEPTS = {
    "M": "Municipal Maintenance",
    "R": "Roads & Bridges",
    "T": "Tourism",
    "S": "Sanitation",
    "E": "Electrical",
    "X": "Traffic",
}
TIERS = {"C": "clear_failure", "N": "clear_noise", "A": "adversarial_near_miss", "E": "emotional_nonstructural"}

# ---------------------------------------------------------------------------------------------
# Authored rows: (language, gold_failure_mode, tier, duplicate_group, asset, dept, raw_text[, rationale])
# Rationale is given for every adversarial_near_miss row (documents the gold choice).
# ---------------------------------------------------------------------------------------------

EXPORT_ROWS = [
    # --- structural: F1 cable corrosion / wire fracture
    ("gu", "F1", "C", "DG01", "J", "M", "ઝૂલતા પુલના મોટા દોરડા(કેબલ)ના તાર પર કાટ લાગેલો છે ને ઉપરથી ખાલી રંગ મારી દીધો છે, હાથ લગાડો તો કાટ નીચે ખરે છે"),
    ("hi", "F1", "C", "DG01", "J", "R", "झूलते पुल की मोटी केबल के तारों में जंग लगी है, ऊपर से बस पेंट पोत दिया, छूने पर भूरा भुरभुरा झड़ता है"),
    ("en", "F1", "C", "DG01", "J", "T", "Main cable wires on hanging bridge are rusty under the new paint, brown flakes coming off when you touch it"),
    ("hinglish", "F1", "C", "", "J", "M", "pul ke left side wale cable me 2-3 taar toote hue latak rahe hai, koi dekh nahi raha"),
    ("mr", "F1", "C", "", "J", "R", "पुलाच्या मुख्य केबलचे काही तार तुटलेले दिसतात, टोकं बाहेर आलीयत आणि गंज चढलाय"),
    ("gu", "F1", "C", "", "J", "T", "પુલ ના છેડે થાંભલા પાસે કેબલ ના તાર છૂટા પડી ગયા છે, એક બે તો તૂટેલા લટકે છે"),
    ("ta", "F1", "C", "", "J", "M", "தொங்கு பாலத்தின் பெரிய கம்பி வடத்தில் துரு பிடித்து சில கம்பிகள் அறுந்து தொங்குகின்றன"),
    ("en", "F1", "A", "", "J", "M", "After the rain there were orange drips coming down from the top ropes onto the walkway, stained my shirt",
     "Orange runoff from the main ropes = rust leaching out of the cable under fresh paint (F1), no 'rust' word used."),
    # --- F2 suspender welding / joints
    ("mr", "F2", "C", "DG02", "J", "R", "पुलाच्या लटकणाऱ्या सळया जुन्या गंजलेल्या सळयांवरच वेल्डिंग करून जोडल्यात, चालताना करकर आवाज येतो"),
    ("hi", "F2", "C", "DG02", "J", "M", "पुल की लटकने वाली छड़ें पुरानी जंग लगी छड़ों पर ही वेल्ड कर दी हैं, चलते वक्त चर्र-चर्र आवाज आती है"),
    ("gu", "F2", "C", "DG02", "J", "R", "પુલ ની લટકતી સળિયા જૂના કાટવાળા સળિયા પર જ વેલ્ડ કરી દીધા છે, ચાલીએ ત્યારે કિચૂડ કિચૂડ અવાજ આવે"),
    ("hinglish", "F2", "C", "", "J", "T", "bridge ke beech me ek joint ka nut bolt dhila hai, haath se ghoom raha hai yaar"),
    ("en", "F2", "C", "", "J", "R", "Several bolts at the plank-to-hanger joints are missing and one rivet head is sheared off, metal squeaks loudly"),
    ("bn", "F2", "C", "", "J", "M", "সেতুর ঝোলানো রডগুলোর জোড়ায় ঝালাই ফেটে গেছে, হাঁটলে ক্যাঁচক্যাঁচ শব্দ হয়"),
    ("ur", "F2", "A", "", "J", "T", "پل پر چلتے ہوئے ہر کچھ قدم پر نیچے سے ٹک ٹک کی آواز آتی ہے جیسے لوہا لوہے سے ٹکرا رہا ہو",
     "Rhythmic metal-on-metal knocking under the deck = loose/failed joint connections (F2)."),
    # --- F3 heavy deck
    ("gu", "F3", "C", "DG03", "J", "R", "લાકડા ના પાટિયા કાઢીને જાડા એલ્યુમિનિયમ ના પતરા ચાર થર માં નાખ્યા છે, પુલ વચ્ચે થી નીચે નમી ગયો લાગે છે"),
    ("hi", "F3", "C", "DG03", "J", "M", "लकड़ी के तख्ते हटाकर भारी एल्युमिनियम की चादरें बिछा दी हैं, पुल बीच में से नीचे झुका हुआ दिखता है"),
    ("hinglish", "F3", "C", "DG03", "J", "T", "purane lakdi ke phatte nikal ke heavy aluminium sheet laga di, beech me pul jhuk gaya hai, koi load test hua bhi?"),
    ("en", "F3", "C", "", "J", "R", "New metal floor sheets look very heavy, the middle of the span hangs lower than before renovation"),
    ("mr", "F3", "C", "", "J", "M", "नवीन पत्रे खूप जड आहेत, पुलाचा मधला भाग आधीपेक्षा खाली गेलेला दिसतो"),
    ("te", "F3", "A", "", "J", "T", "కొత్త నేల మీద నడిస్తే డబ్బా మీద నడిచినట్టు దబదబ శబ్దం, మధ్యలో కొంచెం కిందకు ఉన్నట్టుంది",
     "Hollow drum-like floor plus a slightly low middle = new heavy metal deck sagging (F3)."),
    # --- F4 crowding / sway
    ("gu", "F4", "C", "DG04", "J", "X", "પુલ પર સો કરતાં ઘણા વધારે લોકો ભેગા થઈ જાય છે, આખો પુલ ડાબે જમણે જોરથી ઝૂલે છે, ટિકિટ આપવાનું બંધ જ નથી કરતા"),
    ("hinglish", "F4", "C", "DG04", "J", "X", "pul pe 300-400 log ek saath, pura pul zor zor se jhool raha tha, kuch ladke jaan bujh ke hila rahe the"),
    ("en", "F4", "C", "DG04", "J", "T", "Way too many people let on at once, bridge was swinging side to side so hard people grabbed the ropes"),
    ("mr", "F4", "C", "", "J", "X", "पुलावर प्रचंड गर्दी, सगळे एका तालात चालले की पूल लयीत हेलकावे खातो"),
    ("pa", "F4", "C", "", "J", "T", "ਪੁਲ ਉੱਤੇ ਬਹੁਤ ਭੀੜ ਸੀ, ਪੁਲ ਬੁਰੀ ਤਰ੍ਹਾਂ ਝੂਲ ਰਿਹਾ ਸੀ, ਬੱਚੇ ਡਰ ਗਏ"),
    ("hi", "F4", "A", "", "J", "T", "पुल के बीच खड़े होकर पैरों के नीचे लगातार झुनझुनी सी होती है, पानी की बोतल रखो तो पानी कांपता है",
     "Persistent tingling underfoot and trembling water = continuous deck vibration under pedestrian load (F4)."),
    # --- F5 foundation / pier
    ("gu", "F5", "C", "DG05", "N", "M", "નગરપાલિકા બિલ્ડીંગ ની પાછળની દીવાલ માં પાયા પાસે તિરાડ પડી છે અને દર અઠવાડિયે મોટી થાય છે"),
    ("hi", "F5", "C", "DG05", "N", "M", "नगरपालिका भवन की पिछली दीवार में नींव के पास दरार है, हर हफ्ते चौड़ी होती जा रही है"),
    ("en", "F5", "C", "", "J", "R", "River bank soil next to the bridge tower on Darbargadh side washed away, base of the pillar is exposed"),
    ("mr", "F5", "C", "", "J", "R", "पुलाच्या खांबाजवळची नदीकाठची माती वाहून गेली, खांबाचा पाया उघडा पडलाय आणि सिमेंटचे तुकडे पडतायत"),
    ("kn", "F5", "C", "", "J", "R", "ಸೇತುವೆಯ ಕಂಬದ ಬುಡದಲ್ಲಿ ಮಣ್ಣು ಕೊಚ್ಚಿಹೋಗಿದೆ, ಸಿಮೆಂಟ್ ಚೂರುಗಳು ಉದುರುತ್ತಿವೆ"),
    # --- routine: clear noise
    ("gu", "N0", "N", "DG06", "J", "S", "પુલ ના પ્રવેશ પાસે કચરા ના ઢગલા પડ્યા છે, ગંધ મારે છે, સફાઈ કરાવો"),
    ("hi", "N0", "N", "DG06", "J", "S", "पुल के गेट के पास कचरे का ढेर लगा है, बदबू आती है, सफाई करवाइए"),
    ("en", "N0", "N", "", "J", "T", "Paint on the entry arch is peeling already and ticket line takes 40 minutes on Sunday"),
    ("hinglish", "N0", "N", "", "J", "X", "bridge ke bahar parking ka koi system nahi, bike wale road block kar dete hai"),
    ("mr", "N0", "N", "", "M", "R", "मणी मंदिर रस्त्यावर मोठे खड्डे पडलेत, दुचाकी घसरते"),
    ("gu", "N0", "N", "", "M", "E", "મણિ મંદિર રોડ પર ત્રણ સ્ટ્રીટ લાઈટ બંધ છે, રાતે અંધારું ઘોર"),
    ("hi", "N0", "N", "", "N", "M", "नगरपालिका ऑफिस में पीने के पानी का कूलर खराब है, हफ्ते से"),
    ("en", "N0", "N", "", "N", "S", "Toilets at municipal office are dirty and no water in the taps"),
    ("gu", "N0", "N", "", "J", "T", "ટિકિટ બારી પર ૧૭ રૂપિયા ની જગ્યા એ વધારે પૈસા લે છે, છુટ્ટા પાછા નથી આપતા"),
    ("hinglish", "N0", "N", "", "M", "X", "Mani Mandir ke saamne auto wale beech road pe khade rehte hai, traffic jam roz"),
    ("mr", "N0", "N", "", "J", "S", "पुलाजवळ नदीकाठी प्लास्टिकच्या बाटल्या आणि कचरा साचलाय"),
    ("hi", "N0", "N", "", "M", "E", "मणि मंदिर रोड की स्ट्रीट लाइट दिन में भी जलती रहती है, बिजली की बर्बादी"),
    ("gu", "N0", "N", "", "N", "M", "નગરપાલિકા ની ઓફિસ માં લિફ્ટ બંધ છે, વૃદ્ધો ને ત્રીજા માળે ચડવું પડે છે"),
    ("en", "N0", "N", "", "M", "R", "Speed breaker near Mani Mandir has no white paint, vehicles hit it hard at night"),
    ("bn", "N0", "N", "", "J", "T", "সেতুর টিকিট কাউন্টারে খুব লম্বা লাইন, ছায়ার কোনো ব্যবস্থা নেই"),
    ("hinglish", "N0", "N", "", "J", "S", "gate ke paas paan ki pichkari aur gutka ke packet, bilkul ganda hai"),
    ("gu", "N0", "N", "", "J", "E", "પુલ પર લગાડેલી સજાવટ ની લાઈટો અડધી બંધ છે"),
    ("hi", "N0", "N", "", "J", "T", "टिकट खिड़की पर सिर्फ एक आदमी बैठा है, एक और खिड़की खोलो, धूप में खड़े रहना पड़ता है"),
    ("mr", "N0", "N", "", "N", "S", "नगरपालिका इमारतीच्या मागे गटार तुंबलंय, डास वाढलेत"),
    ("en", "N0", "N", "", "J", "S", "No dustbins along the riverfront walkway, people throw wrappers into the river"),
    ("ta", "N0", "N", "", "M", "R", "மணி மந்திர் சாலையில் பெரிய குழிகள், மழையில் தண்ணீர் தேங்குகிறது"),
    ("gu", "N0", "N", "", "M", "S", "રોડ ની બાજુ ગટર ઉભરાય છે, પાણી રોડ પર આવે છે"),
    ("hinglish", "N0", "N", "", "N", "E", "nagar palika office ke bahar wala transformer raat ko awaaz karta hai aur light chali jaati hai"),
    ("ur", "N0", "N", "", "J", "X", "پل کے پاس شام کو گاڑیوں کی بہت بھیڑ ہوتی ہے، ٹریفک پولیس نہیں ہوتی"),
    ("hi", "N0", "N", "", "N", "M", "नगरपालिका भवन की बाहरी दीवार का पेंट उखड़ रहा है, बहुत गंदा दिखता है"),
    ("gu", "N0", "N", "", "J", "T", "પુલ પાસે બેસવા માટે બાંકડા નથી, વૃદ્ધો ને ઉભા રહેવું પડે"),
    ("mr", "N0", "N", "", "J", "T", "पुलावर फोटोग्राफर लोकांकडून जास्त पैसे घेतात, तिकीट वाल्यांचं त्यांच्याशी साटंलोटं आहे"),
    ("gu", "N0", "N", "", "N", "M", "ઓફિસ ની બારી નો કાચ તૂટેલો છે, વરસાદ માં પાણી અંદર આવે"),
    ("te", "N0", "N", "", "J", "S", "వంతెన దగ్గర చెత్త కుప్పలు, కుక్కలు తిరుగుతున్నాయి"),
    ("hi", "N0", "N", "", "J", "E", "पुल पर रात को लाइट नहीं जलती, मोबाइल की टॉर्च से चलना पड़ता है"),
    ("en", "N0", "N", "", "N", "T", "Municipal office website for property tax is down for a week"),
    ("gu", "N0", "N", "", "M", "X", "મણિ મંદિર પાસે નો-પાર્કિંગ માં ગાડીઓ ઉભી રહે છે, કોઈ દંડ નથી"),
    ("pa", "N0", "N", "", "J", "S", "ਪੁਲ ਦੇ ਗੇਟ ਕੋਲ ਕੂੜਾ ਪਿਆ ਹੈ, ਕੋਈ ਸਫਾਈ ਨਹੀਂ ਕਰਦਾ"),
    ("mr", "N0", "N", "", "M", "E", "मणी मंदिर रस्त्यावरचे सिग्नल दोन दिवस बंद आहेत"),
    ("hinglish", "N0", "N", "", "J", "T", "ticket counter wale bhaiya bahut rude hai, chhutte nahi dete"),
    ("en", "N0", "N", "", "M", "S", "Stray cattle sitting in the middle of Mani Mandir road every evening"),
    ("gu", "N0", "N", "", "N", "E", "નગરપાલિકા હોલ ના પંખા બગડેલા છે, મીટિંગ માં ગરમી થી બેહાલ"),
    # --- routine: adversarial near-misses
    ("en", "N0", "A", "", "M", "E", "Electric wire of streetlight pole near Mani Mandir hanging low, please tie it",
     "A hanging streetlight power wire is an electrical fault, not a load-bearing suspension cable."),
    ("hinglish", "N0", "A", "", "M", "R", "road pe naya tar wala patch dala tha wo ek hafte me ukhad gaya",
     "'tar' here is road bitumen (not wire); a failed road patch is routine maintenance."),
    ("en", "N0", "A", "", "J", "T", "The bridge railing paint has hairline cracks and looks old, needs a repaint before Diwali photos",
     "Cracks are in the paint film on the railing; purely cosmetic, no structural member described."),
    ("gu", "N0", "A", "", "J", "R", "પુલ ના ગેટ પર નવું એલ્યુમિનિયમ નું બોર્ડ લગાવ્યું છે એ ત્રાંસુ છે, સીધું કરાવો",
     "Mentions aluminium but it is a crooked gate signboard, not the deck (not F3)."),
    ("hi", "N0", "A", "", "J", "T", "टिकट लाइन में इतनी भीड़ और धक्का-मुक्की है कि बुजुर्ग गिर जाते हैं, लाइन के लिए रस्सी लगाओ",
     "Crowding is in the ticket queue on land (an N0 anchor phrase), not load on the span."),
    # --- routine: emotional, no physical observation
    ("gu", "N0", "E", "", "J", "T", "આ પુલ કોઈ નો જીવ લેશે, ખાલી પૈસા કમાવા માટે ઉતાવળે ખોલી દીધો, શરમ આવવી જોઈએ"),
    ("hi", "N0", "E", "", "J", "M", "मुझे अपने बच्चों को उस पुल पर भेजने में बहुत डर लगता है, कुछ हो गया तो जिम्मेदार कौन?"),
    ("hinglish", "N0", "E", "", "J", "T", "ye log sirf Diwali ki kamai ke liye pul khol rahe hai, kisi ki jaan jaayegi tab jaagenge kya"),
    ("en", "N0", "E", "", "J", "R", "I am furious, nobody in the municipality answers calls, this bridge is a disaster waiting to happen"),
    ("mr", "N0", "E", "", "J", "T", "या पुलावर जायला भीती वाटते, कोणी काही ऐकतच नाही, आम्ही कुणाकडे जायचं?"),
    ("bn", "N0", "E", "", "J", "M", "এই সেতু একদিন মানুষ মারবে, প্রশাসন ঘুমিয়ে আছে"),
]

VALIDATION_ROWS = [
    # ===== F1 clear (16)
    ("gu", "F1", "C", "", "J", "R", "કેબલ ના ઉપર ના ભાગ માં કાટ ના પોપડા ઊખડે છે, અંદર તાર પાતળા થઈ ગયા દેખાય છે"),
    ("gu", "F1", "C", "DG12", "J", "M", "પુલ ના મુખ્ય દોરડા માં એક તાર તૂટી ને બહાર નીકળી આવ્યો છે, વાગી જાય એવો છે"),
    ("hi", "F1", "C", "", "J", "R", "मुख्य केबल पर नया रंग चढ़ा है पर नीचे से जंग साफ दिख रही है, कई जगह तार फूले हुए हैं"),
    ("hi", "F1", "C", "", "J", "M", "पुल को थामने वाली मोटी रस्सी के दो-तीन तार कट कर अलग हो गए हैं"),
    ("hi", "F1", "C", "", "J", "T", "केबल के लोहे के तार भूरे पड़ गए हैं और कुछ जगह से उधड़ रहे हैं"),
    ("mr", "F1", "C", "", "J", "R", "मुख्य दोरखंडाच्या तारांवर गंजाचे थर, काही तार उसवलेले"),
    ("mr", "F1", "C", "", "J", "M", "केबलचा एक पदर तुटून लोंबकळतोय, रंग देऊन लपवायचा प्रयत्न केलाय"),
    ("hinglish", "F1", "C", "", "J", "R", "main cable pe paint ke neeche jung hi jung, ungli lagao to powder nikalta hai"),
    ("hinglish", "F1", "C", "DG12", "J", "T", "cable ki ek strand tooti hui hai, wire ke sire bahar nikle hai bilkul"),
    ("en", "F1", "C", "", "J", "R", "Thick support cable has rust bubbling through fresh paint, some wires look thinner than others"),
    ("en", "F1", "C", "DG12", "J", "M", "Saw a broken strand sticking out of the main cable near the tower top"),
    ("bn", "F1", "C", "DG11", "J", "R", "সেতুর মোটা তারের দড়িতে মরচে ধরেছে, দুটো তার ছিঁড়ে ঝুলছে"),
    ("ta", "F1", "C", "", "J", "M", "பாலத்தின் முக்கிய கம்பியில் துரு, புதிய பெயிண்ட் அடித்து மறைத்திருக்கிறார்கள்"),
    ("te", "F1", "C", "DG11", "J", "R", "వంతెన పెద్ద తీగ మీద తుప్పు పట్టింది, రెండు తీగలు తెగిపోయాయి"),
    ("ur", "F1", "C", "DG11", "J", "T", "پل کی بڑی تار والی رسی کو زنگ لگا ہے، کچھ تار ٹوٹ کر لٹک رہے ہیں"),
    ("pa", "F1", "C", "DG11", "J", "R", "ਪੁਲ ਦੀ ਮੋਟੀ ਤਾਰ ਨੂੰ ਜੰਗ ਲੱਗਾ ਹੈ ਤੇ ਦੋ ਤਾਰਾਂ ਟੁੱਟੀਆਂ ਹੋਈਆਂ ਨੇ"),
    # ===== F1 adversarial (5)
    ("en", "F1", "A", "", "J", "M", "Brown water keeps dripping from the top ropes even two days after rain",
     "Persistent brown seepage from the main ropes = water carrying rust out of corroded wires (F1)."),
    ("hi", "F1", "A", "", "J", "T", "रंग वाले ने बताया कि रस्सी पर रंग से पहले कुछ साफ नहीं किया, सीधे ऊपर से पोत दिया",
     "Painter admits cables were painted without cleaning = corrosion hidden under paint (F1); intent is a cable-condition warning."),
    ("gu", "F1", "A", "", "J", "R", "બાળકો ને દોરડા પાસે થી ભૂરા રંગ ની ભૂકી ભેગી કરતા જોયા, ઉપર થી ખરે છે",
     "Brown powder falling from the ropes = rust flaking off the cable (F1)."),
    ("mr", "F1", "A", "", "J", "R", "दोरखंडावर काही ठिकाणी रंग फुगून फुटलाय, आतून लालसर पाणी झिरपतंय",
     "Blistered paint with reddish water seeping out = active corrosion beneath paint (F1)."),
    ("hinglish", "F1", "A", "", "J", "M", "cable ko chhua to haath pe laal-bhura rang lag gaya, naya paint tha phir bhi",
     "Red-brown residue rubbing off a freshly painted cable = rust bleeding through paint (F1)."),
    # ===== F2 clear (16)
    ("gu", "F2", "C", "", "J", "R", "લટકતા સળિયા ના સાંધા માં નવું વેલ્ડિંગ જૂના સડેલા લોખંડ પર કર્યું છે, તિરાડ દેખાય છે"),
    ("gu", "F2", "C", "", "J", "M", "પુલ ના પાટિયા ને જોડતા બોલ્ટ ઢીલા છે, કેટલાક તો નીકળી જ ગયા છે"),
    ("gu", "F2", "C", "", "J", "T", "ચાલતા ચાલતા દર સાંધા પાસે કિચૂડ અવાજ આવે છે, લોખંડ ઘસાતું હોય એમ"),
    ("hi", "F2", "C", "", "J", "R", "पुल के जोड़ों पर नए-पुराने लोहे को जोड़ने वाला वेल्ड उखड़ा हुआ है, बीच में गैप दिखता है"),
    ("hi", "F2", "C", "", "J", "M", "हैंगर वाली छड़ के नट ढीले हैं, हाथ से घूम जाते हैं"),
    ("hi", "F2", "C", "", "J", "R", "जोड़ पर लगी कीलें (रिवेट) टूटी पड़ी हैं, नीचे नदी में गिर रही होंगी"),
    ("mr", "F2", "C", "", "J", "R", "लोंबकळणाऱ्या सळयांचे सांधे सैल झालेत, चालताना धातूचा करकर आवाज"),
    ("mr", "F2", "C", "DG14", "J", "M", "जुन्या गंजलेल्या हँगरवर नवीन तुकडा वेल्डिंग करून चिकटवलाय, बदललाच नाही"),
    ("hinglish", "F2", "C", "DG14", "J", "R", "jodon pe welding ekdum kachchi hai, purana zang laga rod aur naya rod bas chipka diya"),
    ("hinglish", "F2", "C", "DG13", "J", "T", "har joint pe chun-chun awaaz, nut bolt dheele, kisi ne tight hi nahi kiye"),
    ("en", "F2", "C", "DG14", "J", "R", "Old hanger rods were not replaced, they just welded new pieces onto the rusty ends"),
    ("en", "F2", "C", "", "J", "M", "Bolts at several deck joints are loose and a couple of rivets are snapped, metal clanks when walking"),
    ("bn", "F2", "C", "DG13", "J", "R", "সেতুর জোড়াগুলোর বোল্ট ঢিলে, হাঁটলে লোহার ক্যাঁচক্যাঁচ আওয়াজ"),
    ("ta", "F2", "C", "DG13", "J", "M", "பாலத்தின் இணைப்புகளில் போல்ட்கள் தளர்ந்துள்ளன, நடக்கும் போது இரும்பு கிறீச் சத்தம்"),
    ("kn", "F2", "C", "DG13", "J", "R", "ಸೇತುವೆಯ ಜೋಡಣೆಗಳಲ್ಲಿ ಬೋಲ್ಟ್‌ಗಳು ಸಡಿಲವಾಗಿವೆ, ನಡೆದಾಗ ಕಿರ್ರ್ ಶಬ್ದ ಬರುತ್ತದೆ"),
    ("ml", "F2", "C", "", "J", "T", "പാലത്തിന്റെ തൂക്കുകമ്പികളുടെ വെൽഡിംഗ് പൊട്ടിയിരിക്കുന്നു, നടക്കുമ്പോൾ ലോഹത്തിന്റെ കിരുകിരുപ്പ് ശബ്ദം"),
    # ===== F2 adversarial (5)
    ("en", "F2", "A", "", "J", "R", "Every evening when it cools down there is a tick-tick-tick from the hangers, like a clock",
     "Repeated ticking at hangers as temperature drops = slip/movement at loose or badly welded joints (F2)."),
    ("hi", "F2", "A", "", "J", "M", "पुल पर कुछ जगह लोहे पर नए चमकदार पैबंद लगे हैं और बगल में पुराना काला लोहा, दोनों के बीच बारीक लाइन",
     "Shiny new patches fused to old blackened iron with a fine line between = new-on-old welded suspenders (F2)."),
    ("gu", "F2", "A", "", "J", "T", "પુલ પર ચાલીએ ત્યારે નીચે થી કોઈ લોખંડ નો ટુકડો હલતો હોય એમ ટક-ટક થાય",
     "Knocking as if a loose iron piece moves underfoot = loose connection in the deck/hanger joint (F2)."),
    ("mr", "F2", "A", "", "J", "R", "पुलाखालून नावेत जाताना वरून छोटे नट-बोल्ट पाण्यात पडताना पाहिले",
     "Fasteners dropping from the bridge into the river = joints losing bolts (F2)."),
    ("hinglish", "F2", "A", "", "J", "M", "bridge pe khade ho to ek hanger halki si hil rahi hai baaki sab steady, ajeeb laga",
     "A single hanger moving while others are steady = failed suspender connection (F2), not global sway."),
    # ===== F3 clear (16)
    ("gu", "F3", "C", "", "J", "R", "જૂના લાકડા ના પાટિયા ની જગ્યા એ ભારે ધાતુ ના પતરા નાખ્યા, પુલ પહેલાં કરતા નીચો લાગે છે"),
    ("gu", "F3", "C", "", "J", "M", "એલ્યુમિનિયમ ના ચાર-ચાર પડ વાળા પતરા, આટલું વજન આ જૂનો પુલ ઝીલી શકશે? કોઈ ચકાસણી થઈ નથી"),
    ("gu", "F3", "C", "", "J", "T", "પુલ નો વચલો ભાગ નમી ગયો છે, બંને છેડા ઊંચા અને વચ્ચે ખાડો હોય એમ"),
    ("hi", "F3", "C", "", "J", "R", "पुराने हल्के लकड़ी के फट्टों की जगह मोटी धातु की परतें, पुल का वजन बहुत बढ़ गया होगा"),
    ("hi", "F3", "C", "", "J", "M", "पुल का बीच वाला हिस्सा नीचे लटक गया है, पहले सीधा था"),
    ("hi", "F3", "C", "", "J", "R", "नई फर्श की चादरें इतनी भारी हैं कि चार लोग मिलकर एक उठा रहे थे, वजन की कोई जांच नहीं हुई"),
    ("mr", "F3", "C", "DG16", "J", "R", "लाकडी फळ्यांच्या जागी जाड अ‍ॅल्युमिनियमचे पत्रे बसवलेत, पूल मधोमध झुकलाय"),
    ("mr", "F3", "C", "", "J", "M", "नवीन फरशीचं वजन जास्त आहे, पूल खाली वाकलेला वाटतो, तपासणी झाली का?"),
    ("hinglish", "F3", "C", "DG16", "J", "T", "naya floor bahut bhaari hai, char layer aluminium, pul beech me se latak gaya"),
    ("hinglish", "F3", "C", "", "J", "R", "lakdi hata ke metal ki chadar, itna wazan kisne approve kiya? koi testing nahi hui"),
    ("en", "F3", "C", "DG16", "J", "R", "They replaced the light wooden planks with thick aluminium plates, the deck sags in the middle now"),
    ("en", "F3", "C", "", "J", "M", "Workers said the new floor is four layers of metal sheet, nobody tested if the old bridge can carry that weight"),
    ("bn", "F3", "C", "DG15", "J", "R", "কাঠের তক্তার বদলে ভারী অ্যালুমিনিয়ামের পাত বসিয়েছে, সেতুর মাঝখানটা ঝুলে পড়েছে"),
    ("ta", "F3", "C", "DG15", "J", "T", "மரப் பலகைகளுக்குப் பதிலாக கனமான அலுமினியத் தகடுகள், பாலத்தின் நடுப்பகுதி கீழே தொங்குகிறது"),
    ("te", "F3", "C", "DG15", "J", "R", "చెక్క పలకలు తీసి బరువైన అల్యూమినియం రేకులు వేశారు, వంతెన మధ్యలో కిందకు వంగింది"),
    ("ur", "F3", "C", "DG15", "J", "M", "لکڑی کے تختوں کی جگہ بھاری ایلومینیم کی چادریں لگا دیں، پل بیچ سے جھک گیا ہے"),
    # ===== F3 adversarial (5)
    ("en", "F3", "A", "", "J", "T", "Walking from the ends to the middle feels like going slightly downhill, never noticed that before the repair",
     "Perceived downhill slope toward mid-span after renovation = deck sag from added weight (F3)."),
    ("hi", "F3", "A", "", "J", "R", "नए फर्श पर चलो तो ढोल जैसी धम-धम आवाज आती है और बीच में पैर थोड़ा नीचे जाता है",
     "Drum-like new floor that gives slightly at mid-span = heavy metal deck sagging (F3)."),
    ("gu", "F3", "A", "", "J", "M", "રિપેર પછી પુલ ના દોરડા પહેલા કરતા વધારે તંગ દેખાય છે, જાણે ભાર થી ખેંચાઈ ગયા હોય",
     "Ropes visibly tauter after repair as if stretched by weight = increased permanent load (F3)."),
    ("mr", "F3", "A", "", "J", "R", "दुरुस्तीनंतर पुलाखालून नाव जाताना डोकं वाकवावं लागतं, आधी लागत नव्हतं",
     "Boatmen now duck under the span = deck hangs lower than before renovation (F3)."),
    ("hinglish", "F3", "A", "", "J", "T", "renovation ke baad truck bhar ke chadar aayi thi, mazdoor bole ye sab pul pe hi lagegi",
     "Truckloads of sheet metal destined for the deck = unverified added weight (F3)."),
    # ===== F4 clear (16)
    ("gu", "F4", "C", "DG18", "J", "X", "રવિવારે પુલ પર ચારસો-પાંચસો લોકો, પુલ એટલો હાલે કે ઉભા રહેવાતું નહોતું"),
    ("gu", "F4", "C", "", "J", "T", "છોકરાઓ જાણી જોઈ ને કૂદી ને પુલ ને હલાવે છે, આખો પુલ ઝૂલા ની જેમ ઝૂલે છે"),
    ("gu", "F4", "C", "", "J", "X", "ટિકિટ પર કોઈ મર્યાદા નથી, જેટલા આવે એટલા ને પુલ પર ચડાવી દે છે, પુલ ડોલે છે"),
    ("hi", "F4", "C", "DG18", "J", "X", "पुल पर क्षमता से कई गुना ज्यादा लोग चढ़ा दिए, पूरा पुल जोर-जोर से झूल रहा था"),
    ("hi", "F4", "C", "", "J", "T", "भीड़ एक साथ कदम मिलाकर चले तो पुल लय में ऊपर-नीचे होने लगता है, डर लगता है"),
    ("hi", "F4", "C", "", "J", "X", "कुछ लड़के रस्सियां पकड़ कर पुल को जानबूझकर हिला रहे थे और गार्ड कुछ नहीं बोला"),
    ("mr", "F4", "C", "", "J", "X", "पुलावर शेकडो लोक, पूल डावीकडे-उजवीकडे जोरात हलत होता, लोक दोरी धरून उभे"),
    ("mr", "F4", "C", "", "J", "T", "तिकीट विक्रीला मर्यादाच नाही, पुलावर माणसं मावत नव्हती आणि पूल झोके घेत होता"),
    ("hinglish", "F4", "C", "DG18", "J", "X", "itni bheed thi ki pul pe jagah nahi, pura bridge jhoole ki tarah hil raha tha"),
    ("hinglish", "F4", "C", "", "J", "T", "sab log ek saath chalte hai to pul upar neeche hone lagta hai, rhythm me, bahut dar laga"),
    ("en", "F4", "C", "DG18", "J", "X", "Hundreds of people on the bridge at once, it was swaying so badly I had to hold the side rope"),
    ("en", "F4", "C", "", "J", "T", "No limit on tickets, guards let everyone on, deck bouncing up and down with the crowd walking in step"),
    ("bn", "F4", "C", "DG17", "J", "X", "সেতুর উপর প্রচণ্ড ভিড়, পুরো সেতু ভীষণভাবে দুলছিল"),
    ("ta", "F4", "C", "DG17", "J", "T", "பாலத்தில் அளவுக்கு மீறிய கூட்டம், பாலம் பயங்கரமாக ஆடிக்கொண்டிருந்தது"),
    ("ml", "F4", "C", "DG17", "J", "X", "പാലത്തിൽ വലിയ തിരക്ക്, പാലം വല്ലാതെ ആടിയുലയുന്നുണ്ടായിരുന്നു"),
    ("pa", "F4", "C", "DG17", "J", "T", "ਪੁਲ ਉੱਤੇ ਸਮਰੱਥਾ ਤੋਂ ਵੱਧ ਲੋਕ, ਪੁਲ ਜ਼ੋਰ ਨਾਲ ਹਿੱਲ ਰਿਹਾ ਸੀ"),
    # ===== F4 adversarial (5)
    ("en", "F4", "A", "", "J", "T", "My dog refused to step on the bridge today, kept pulling back, and I could feel a low hum under my feet",
     "Low hum felt underfoot (animal reacting to it) = sustained deck vibration (F4)."),
    ("hi", "F4", "A", "", "J", "X", "पुल पर खड़े-खड़े चक्कर सा आता है, जैसे नाव में खड़े हों",
     "Boat-like dizziness while standing still = continuous lateral sway of the deck (F4)."),
    ("gu", "F4", "A", "", "J", "T", "પુલ પર મોબાઈલ થી વીડિયો લઉં તો આખો વીડિયો હાલતો આવે, હાથ સ્થિર હોય તો પણ",
     "Video shakes even with a steady hand = the deck itself is moving (F4)."),
    ("mr", "F4", "A", "", "J", "E", "संध्याकाळी गर्दी वाढली की पुलावरच्या दिव्यांच्या माळा झुलायला लागतात",
     "Decorative light strings start swinging when the crowd grows = crowd-induced sway (F4); filed under Electrical but intent is structural."),
    ("hinglish", "F4", "A", "", "J", "T", "aaj kal local log pul pe nahi jaate, bolte hai shaam ko wahan jaana theek nahi",
     "Locals avoiding the bridge in the evening crowd hours = informal community risk signal (F4, cf. PRD 'river shortcut')."),
    # ===== F5 clear (16)
    ("gu", "F5", "C", "", "J", "R", "પુલ ના થાંભલા ના પાયા પાસે નદી નું પાણી માટી ખોતરી ગયું છે, પાયો દેખાય છે"),
    ("gu", "F5", "C", "", "J", "R", "ટાવર ના નીચે ના ભાગ માં કોંક્રિટ ના પોપડા ખરે છે, સળિયા દેખાય છે"),
    ("gu", "F5", "C", "", "N", "M", "નગરપાલિકા બિલ્ડીંગ ના પાયા પાસે ની તિરાડ હવે આંગળી જાય એટલી પહોળી થઈ ગઈ"),
    ("hi", "F5", "C", "DG20", "J", "R", "पुल के खंभे के नीचे की मिट्टी नदी बहा ले गई, नींव खुली पड़ी है"),
    ("hi", "F5", "C", "", "J", "R", "पिलर के नीचे सीमेंट टूट कर गिर रहा है और अंदर की सरिया दिख रही है"),
    ("hi", "F5", "C", "", "R", "R", "नदी किनारे की दीवार में नीचे से दरारें बढ़ रही हैं, किनारा धंस रहा है"),
    ("mr", "F5", "C", "", "J", "R", "पुलाच्या टॉवरच्या पायथ्याला मोठी भेग पडलीय, दर पावसाळ्यात वाढते"),
    ("mr", "F5", "C", "", "R", "R", "नदीकाठची माती खचतेय, पुलाच्या खांबाभोवती खड्डा तयार झालाय"),
    ("hinglish", "F5", "C", "DG20", "J", "R", "pul ke pillar ke neeche ki mitti beh gayi, base khula dikh raha hai"),
    ("hinglish", "F5", "C", "", "N", "M", "nagar palika building ki neev ke paas wali daraar har mahine badi ho rahi hai"),
    ("en", "F5", "C", "DG20", "J", "R", "The river has eaten away the bank around the bridge pillar, you can see the bottom of the foundation"),
    ("en", "F5", "C", "", "J", "R", "Concrete chunks falling off the tower base, rusty rods showing, crack running up the side"),
    ("bn", "F5", "C", "DG19", "J", "R", "সেতুর থামের গোড়ায় মাটি ধুয়ে গেছে, ভিত বেরিয়ে পড়েছে"),
    ("ta", "F5", "C", "DG19", "J", "R", "பாலத்தின் தூண் அடியில் மண் அரித்துச் சென்றுவிட்டது, அஸ்திவாரம் தெரிகிறது"),
    ("te", "F5", "C", "DG19", "J", "R", "వంతెన స్తంభం అడుగున మట్టి కొట్టుకుపోయింది, పునాది బయటపడింది"),
    ("or", "F5", "C", "DG19", "J", "R", "ପୋଲର ଖୁଣ୍ଟ ତଳୁ ମାଟି ଧୋଇ ହୋଇଯାଇଛି, ମୂଳଦୁଆ ଦେଖାଯାଉଛି"),
    # ===== F5 adversarial (5)
    ("en", "F5", "A", "", "R", "R", "Boatmen say the river is cutting into the bank near the bridge tower, their mooring post fell in last week",
     "Bank erosion next to the tower, evidenced by a collapsed mooring post = undermining of the pier foundation (F5)."),
    ("hi", "F5", "A", "", "J", "S", "पुल के नीचे बच्चे खेलते हैं, उन्हें पानी में सीमेंट के टुकड़े और ईंटें मिल रही हैं",
     "Concrete/brick fragments in the river under the bridge = pier/base material breaking away (F5)."),
    ("gu", "F5", "A", "", "R", "R", "નદી કિનારે ચાલવાની પગદંડી પુલ ના થાંભલા પાસે બેસી ગઈ છે, પહેલા સપાટ હતી",
     "Footpath sinking right beside the pillar = ground settlement around the foundation (F5)."),
    ("mr", "F5", "A", "", "J", "M", "पुलाच्या टॉवरजवळ दरवाजा आधी नीट लागायचा, आता घासतो आणि भिंतीत बारीक रेघ दिसते",
     "Door at the tower now binds and a hairline crack appears = differential settlement of the tower base (F5)."),
    ("hinglish", "F5", "A", "", "R", "R", "kinare ke ped jo pillar ke paas the wo jhuk gaye, jaise neeche se zameen khisak rahi ho",
     "Trees near the pillar leaning as if ground is sliding = riverbank slope moving at the foundation (F5)."),
    # ===== N0 clear noise (60)
    ("gu", "N0", "N", "", "J", "M", "પુલ ના પ્રવેશદ્વાર ના રંગ ના પોપડા ઉખડી ગયા છે, નવો રંગ કરાવો"),
    ("gu", "N0", "N", "", "J", "T", "ટિકિટ ની લાઈન બહુ લાંબી છે, તડકા માં કલાક ઉભા રહેવું પડે છે"),
    ("gu", "N0", "N", "", "R", "S", "રિવરફ્રન્ટ પર કચરાપેટી ભરાઈ ગઈ છે, કોઈ ખાલી કરતું નથી"),
    ("gu", "N0", "N", "", "M", "E", "મણિ મંદિર રોડ પર સ્ટ્રીટ લાઈટ ઝબકે છે"),
    ("gu", "N0", "N", "", "J", "X", "પાર્કિંગ ની જગ્યા નથી, લોકો રોડ પર ગાડી મૂકી દે છે"),
    ("gu", "N0", "N", "", "N", "S", "નગરપાલિકા ના શૌચાલય માં પાણી નથી અને ગંદકી છે"),
    ("gu", "N0", "N", "", "M", "R", "રોડ પર ખાડા પડી ગયા છે, વરસાદ માં પાણી ભરાય છે"),
    ("gu", "N0", "N", "", "R", "M", "પુલ પાસે ના બગીચા માં ઘાસ ઉગી ગયું છે, કાપણી કરાવો"),
    ("gu", "N0", "N", "", "N", "M", "ઓફિસ માં જન્મ પ્રમાણપત્ર માટે ત્રણ ધક્કા ખવડાવ્યા"),
    ("gu", "N0", "N", "", "R", "E", "રાતે રિવરફ્રન્ટ પર લાઈટ નથી, દારૂડિયા બેસે છે"),
    ("gu", "N0", "N", "", "J", "T", "ટિકિટ બારી વાળા છુટ્ટા પૈસા નથી આપતા"),
    ("gu", "N0", "N", "", "M", "X", "રસ્તા પર રખડતા ઢોર થી ટ્રાફિક જામ થાય છે"),
    ("hi", "N0", "N", "", "J", "S", "पुल के गेट पर पान की पीक और गंदगी, रोज सफाई होनी चाहिए"),
    ("hi", "N0", "N", "", "J", "T", "टिकट काउंटर पर लाइन बहुत लंबी है, दो खिड़कियां खोलो"),
    ("hi", "N0", "N", "", "M", "E", "मणि मंदिर रोड पर स्ट्रीट लाइटें तीन दिन से बंद हैं"),
    ("hi", "N0", "N", "", "N", "E", "नगरपालिका दफ्तर में पंखे और लाइट खराब हैं"),
    ("hi", "N0", "N", "", "R", "M", "रिवरफ्रंट पर बैठने की बेंचें टूटी हुई हैं, पेंट भी उतरा हुआ"),
    ("hi", "N0", "N", "", "J", "X", "पार्किंग वाले मनमर्जी पैसे लेते हैं, कोई रसीद नहीं"),
    ("hi", "N0", "N", "", "M", "R", "सड़क पर गड्ढे इतने हैं कि स्कूटर वाले गिर जाते हैं"),
    ("hi", "N0", "N", "", "M", "S", "नाली का पानी सड़क पर बह रहा है, मच्छर बढ़ गए हैं"),
    ("hi", "N0", "N", "", "J", "S", "पुल के पास खाने-पीने के ठेलों से बहुत कचरा फैलता है"),
    ("hi", "N0", "N", "", "N", "M", "दफ्तर का बाबू हर काम के लिए कल आना बोलता है"),
    ("hi", "N0", "N", "", "J", "E", "पुल पर लगे सजावटी बल्ब आधे फ्यूज हैं"),
    ("hi", "N0", "N", "", "M", "X", "चौराहे पर ट्रैफिक सिग्नल बंद है, पुलिस भी नहीं रहती"),
    ("mr", "N0", "N", "", "J", "M", "पुलाच्या प्रवेशद्वाराचा रंग उडालाय, नवीन रंग लावा"),
    ("mr", "N0", "N", "", "J", "T", "तिकीटाची रांग खूप मोठी, सावलीची सोय नाही"),
    ("mr", "N0", "N", "", "M", "E", "रस्त्यावरचे दिवे बंद आहेत, रात्री अंधार"),
    ("mr", "N0", "N", "", "R", "S", "नदीकाठावर कचऱ्याचे ढीग, दुर्गंधी येते"),
    ("mr", "N0", "N", "", "N", "S", "नगरपालिकेच्या स्वच्छतागृहात पाणी नाही"),
    ("mr", "N0", "N", "", "M", "R", "रस्त्यावर खड्डेच खड्डे, पावसात पाणी साचतं"),
    ("mr", "N0", "N", "", "J", "X", "गाड्या कुठेही उभ्या करतात, वाहतूक कोंडी होते"),
    ("mr", "N0", "N", "", "R", "M", "उद्यानात पिण्याच्या पाण्याची सोय नाही"),
    ("mr", "N0", "N", "", "N", "M", "कार्यालयात अर्ज घेतला पण पावती दिली नाही"),
    ("hinglish", "N0", "N", "DG22", "J", "S", "bridge ke gate pe itna kachra hai, koi safai wala aata hi nahi"),
    ("hinglish", "N0", "N", "", "J", "T", "ticket line bahut lambi hai bhai, ek hi counter khula hai"),
    ("hinglish", "N0", "N", "", "M", "E", "streetlight band hai pure road pe, raat ko dar lagta hai chalne me"),
    ("hinglish", "N0", "N", "", "J", "X", "parking ka koi intezaam nahi, gaadi kahan lagaye"),
    ("hinglish", "N0", "N", "", "M", "R", "road pe gaddhe hi gaddhe, kamar toot gayi"),
    ("hinglish", "N0", "N", "", "J", "M", "gate wala paint ukhad raha hai, photo me accha nahi lagta"),
    ("hinglish", "N0", "N", "", "N", "M", "nagar palika office me certificate ke liye paisa maang rahe"),
    ("hinglish", "N0", "N", "", "R", "S", "riverfront pe dustbin nahi hai, log nadi me plastic phenk rahe"),
    ("hinglish", "N0", "N", "", "M", "X", "signal kharab hai chowk pe, roz jam lagta hai"),
    ("en", "N0", "N", "", "J", "M", "Paint on the bridge entrance gate is peeling and the area smells of garbage"),
    ("en", "N0", "N", "", "J", "T", "Ticket counter has only one window open, queue goes till the road"),
    ("en", "N0", "N", "", "R", "E", "Streetlights on the riverfront path don't work after 9 pm"),
    ("en", "N0", "N", "", "J", "X", "No parking space near the bridge, cars block the main road"),
    ("en", "N0", "N", "", "M", "R", "Potholes all along Mani Mandir road, water logging after rain"),
    ("en", "N0", "N", "", "N", "S", "Public toilet near municipal office is filthy and locked half the day"),
    ("en", "N0", "N", "", "M", "S", "Garbage collection van has not come to our lane for 4 days"),
    ("en", "N0", "N", "", "R", "M", "Riverfront garden lawn is overgrown and the fountain doesn't work"),
    ("en", "N0", "N", "", "N", "M", "Municipal office queue for water connection takes the whole day"),
    ("en", "N0", "N", "", "J", "X", "Traffic signal at the bridge junction is blinking yellow all day"),
    ("bn", "N0", "N", "DG21", "J", "T", "সেতুর গেটের রং উঠে গেছে, আর টিকিটের লাইন খুব লম্বা"),
    ("ta", "N0", "N", "DG21", "J", "T", "பாலத்தின் வாசல் பெயிண்ட் உதிர்ந்து விட்டது, டிக்கெட் வரிசை மிக நீளம்"),
    ("te", "N0", "N", "DG21", "J", "T", "వంతెన గేటు రంగు ఊడిపోయింది, టికెట్ క్యూ చాలా పొడవుగా ఉంది"),
    ("ur", "N0", "N", "DG22", "J", "S", "پل کے گیٹ کے پاس کچرا پڑا ہے، صفائی نہیں ہوتی"),
    ("pa", "N0", "N", "", "M", "R", "ਸੜਕ ਤੇ ਬਹੁਤ ਟੋਏ ਹਨ, ਮੀਂਹ ਵਿੱਚ ਪਾਣੀ ਭਰ ਜਾਂਦਾ ਹੈ"),
    ("kn", "N0", "N", "", "M", "E", "ರಸ್ತೆ ದೀಪಗಳು ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ, ರಾತ್ರಿ ಕತ್ತಲು"),
    ("ml", "N0", "N", "DG22", "J", "S", "പാലത്തിനടുത്ത് മാലിന്യം കുന്നുകൂടിയിരിക്കുന്നു"),
    ("or", "N0", "N", "", "M", "R", "ରାସ୍ତାରେ ବହୁତ ଗାତ, ବର୍ଷାରେ ପାଣି ଜମିଯାଉଛି"),
    # ===== N0 emotional, no physical observation (25)
    ("gu", "N0", "E", "", "J", "T", "આ પુલ પર જવા માં મને બહુ બીક લાગે છે, તંત્ર ને કંઈ પડી નથી"),
    ("gu", "N0", "E", "", "J", "M", "કોઈ મરશે ત્યારે જ જાગશો? શરમ કરો નગરપાલિકા વાળા"),
    ("gu", "N0", "E", "", "J", "T", "આ કોન્ટ્રાક્ટર બધા ચોર છે, ફક્ત દિવાળી ની કમાણી માટે પુલ ખોલ્યો"),
    ("gu", "N0", "E", "", "J", "T", "મારી મા એ કીધું કે આ પુલ પર ના જતો, મને પણ ડર લાગે છે"),
    ("gu", "N0", "E", "", "N", "M", "હું બહુ ગુસ્સા માં છું, ફરિયાદ કરી પણ કોઈ જવાબ જ નથી આપતું"),
    ("hi", "N0", "E", "", "J", "R", "ये पुल किसी दिन बड़ा हादसा करेगा, मेरी बात लिख लो"),
    ("hi", "N0", "E", "", "J", "M", "प्रशासन सो रहा है, आम आदमी की जान की कोई कीमत नहीं"),
    ("hi", "N0", "E", "", "J", "T", "मुझे उस पुल पर जाने से डर लगता है, बच्चों को कभी नहीं ले जाऊंगा"),
    ("hi", "N0", "E", "", "J", "T", "कंपनी वालों को बस पैसे से मतलब है, लोगों की सुरक्षा से नहीं"),
    ("hi", "N0", "E", "", "N", "M", "शिकायत पर शिकायत की, कोई सुनता ही नहीं, बहुत गुस्सा आता है"),
    ("mr", "N0", "E", "", "J", "R", "हा पूल एखाद्या दिवशी लोकांचा जीव घेणार, कोणालाच काळजी नाही"),
    ("mr", "N0", "E", "", "N", "M", "तक्रार करून कंटाळलो, अधिकारी फक्त टोलवाटोलवी करतात"),
    ("mr", "N0", "E", "", "J", "T", "माझ्या मुलांना तिकडे पाठवायची भीती वाटते"),
    ("hinglish", "N0", "E", "DG23", "J", "R", "ye pul ek din kisi ki jaan lega, likh ke le lo"),
    ("hinglish", "N0", "E", "", "N", "M", "itna gussa aata hai, koi sunta hi nahi, sab paise khaane me lage hai"),
    ("hinglish", "N0", "E", "", "J", "T", "mujhe darr lagta hai us bridge pe jaane me, family ko mana kar diya"),
    ("hinglish", "N0", "E", "", "J", "M", "sarkar so rahi hai, jab tak koi marega nahi tab tak kuch nahi hoga"),
    ("en", "N0", "E", "DG23", "J", "R", "This bridge is going to kill someone and nobody in charge seems to care"),
    ("en", "N0", "E", "", "J", "T", "I am scared to take my kids there, it just feels unsafe and the authorities are useless"),
    ("en", "N0", "E", "", "J", "T", "Absolutely disgusted with the contractor, they only care about ticket money"),
    ("en", "N0", "E", "", "N", "M", "Filed three complaints, zero response, the system is a joke"),
    ("bn", "N0", "E", "", "J", "T", "এই সেতুতে যেতে আমার খুব ভয় করে, কেউ কিছু শোনে না"),
    ("ta", "N0", "E", "DG23", "J", "R", "இந்த பாலம் யாரையாவது கொல்லப் போகிறது, அதிகாரிகள் தூங்குகிறார்கள்"),
    ("ur", "N0", "E", "DG23", "J", "R", "یہ پل کسی دن جان لے گا، انتظامیہ کو کوئی فکر نہیں"),
    ("te", "N0", "E", "", "J", "T", "ఆ వంతెన మీదకు వెళ్ళాలంటే భయంగా ఉంది, ఎవరూ పట్టించుకోవడం లేదు"),
    # ===== N0 adversarial near-miss (20)
    ("en", "N0", "A", "", "J", "M", "Hairline cracks in the paint on the bridge railing, looks shabby, please repaint",
     "'Cracks' are in the paint coat on a railing; cosmetic (N0 peeling paint)."),
    ("hi", "N0", "A", "", "J", "T", "टिकट काउंटर की कांच की खिड़की में दरार है, कभी भी टूट सकती है",
     "Crack in ticket-window glass: a fixture, not a load-bearing element."),
    ("gu", "N0", "A", "", "J", "X", "પાર્કિંગ ની લાઈન માં ગાડીઓ ની એટલી ભીડ કે ધક્કા-મુક્કી થાય છે",
     "Crowd/pushing is in the parking area, not on the span (traffic issue)."),
    ("mr", "N0", "A", "", "R", "M", "उद्यानातील झोपाळ्याच्या साखळ्या गंजल्यात, मुलांच्या हाताला लागतो",
     "Rusty chains on a garden swing: rust, but playground equipment, not bridge cable."),
    ("hinglish", "N0", "A", "", "M", "E", "streetlight ka wire latak raha hai pole se, koi tie kar do",
     "Dangling streetlight wire is an electrical fault, not a suspension cable."),
    ("en", "N0", "A", "", "J", "M", "The new aluminium name board at the gate is heavy and slightly tilted, fix it",
     "Heavy aluminium refers to a gate signboard, not deck sheets (not F3)."),
    ("hi", "N0", "A", "", "R", "T", "पुल के पास वाले मेले के झूले बहुत तेज़ झूलते हैं, बच्चों के लिए खतरनाक",
     "Swinging is of fairground rides near the bridge, not the bridge deck."),
    ("gu", "N0", "A", "", "M", "R", "રોડ ના ડિવાઇડર માં તિરાડ પડી છે અને રંગ ઉખડી ગયો છે",
     "Cracked, unpainted road divider: minor road furniture defect, routine."),
    ("mr", "N0", "A", "", "N", "M", "नगरपालिका इमारतीच्या भिंतीवरचं प्लास्टर निघालंय, ओल आलीय",
     "Plaster falling off with damp: surface finish/moisture issue, no foundation crack or settlement described."),
    ("hinglish", "N0", "A", "", "J", "T", "gate ke bahar selfie point pe itni bheed ki ticket line aage hi nahi badhti",
     "Crowd at a selfie point blocks the queue outside the gate; queue management, not span loading."),
    ("en", "N0", "A", "", "J", "S", "Rusty old dustbins near the bridge entrance, replace them",
     "Rust on dustbins: sanitation equipment, not a structural member."),
    ("hi", "N0", "A", "", "R", "S", "नदी किनारे के घाट की सीढ़ियों पर काई जमी है, लोग फिसलते हैं",
     "Algae on ghat steps by the river: cleaning issue, no erosion or settlement."),
    ("gu", "N0", "A", "", "J", "E", "પુલ પર ના ડેકોરેશન ના લાઈટ ના વાયર ઢીલા લટકે છે",
     "Loose decorative-light wiring: electrical, not cable or hanger."),
    ("bn", "N0", "A", "", "J", "T", "টিকিট কাউন্টারের টিনের চাল মরচে ধরে ফুটো হয়ে গেছে, বৃষ্টির জল পড়ে",
     "Rusted, leaking tin roof of the ticket booth: building upkeep, not the bridge."),
    ("en", "N0", "A", "", "J", "M", "Loud creaking from the old wooden gate at the entrance every time it opens",
     "Creaking comes from a gate hinge, not a bridge joint (not F2)."),
    ("hinglish", "N0", "A", "", "J", "T", "bridge ka naam wala board ka paint fade ho gaya, kuch padh nahi sakte",
     "Faded signboard paint: cosmetic."),
    ("mr", "N0", "A", "", "R", "S", "नदीत पाणी कमी झाल्यामुळे घाण दिसते, वास येतो",
     "Low river level exposing dirt: sanitation, no bank erosion at a structure."),
    ("hi", "N0", "A", "", "M", "R", "मणि मंदिर रोड पर नई टाइल्स लगाईं वो उखड़ रही हैं",
     "New paving tiles coming loose: road surface finishing, routine."),
    ("ta", "N0", "A", "", "J", "T", "டிக்கெட் கவுண்டர் அருகே கூட்டம் அதிகம், தள்ளுமுள்ளு",
     "Crowding and pushing at the ticket counter (N0 ticket queue), not on the span."),
    ("en", "N0", "A", "", "R", "T", "Fewer tourists are coming to the riverfront since the food stalls were removed",
     "Reduced footfall with an explicit non-safety cause (stalls removed); contrast with PRD 'river shortcut' preset."),
]

# Replay (single asset MORBI_JHULTO_PUL): (day_of_oct, language, mode, duplicate_group, dept, raw_text)
REPLAY_ROWS = [
    # Oct 26 — reopening day: mostly routine, isolated F1 / F3
    (26, "gu", "N0", "", "T", "આજે પુલ ફરી ખુલ્યો, ટિકિટ માટે બહુ લાંબી લાઈન, પીવાના પાણી ની વ્યવસ્થા નથી"),
    (26, "hi", "N0", "", "S", "उद्घाटन के बाद पुल के गेट पर फूल-मालाओं और प्लास्टिक का कचरा पड़ा है"),
    (26, "hinglish", "N0", "", "X", "reopening ke din bridge road pe bahut traffic, koi police wala nahi"),
    (26, "en", "N0", "", "T", "Ticket price board is not visible, people arguing with counter staff"),
    (26, "mr", "N0", "", "E", "पुलाच्या रोषणाईचे काही दिवे लागत नाहीत"),
    (26, "gu", "N0", "", "X", "પુલ ની બહાર રોડ પર રીક્ષા વાળા એ રસ્તો રોકી રાખ્યો છે"),
    (26, "gu", "F1", "", "R", "નવો રંગ કર્યો છે પણ મોટા કેબલ પર નીચે થી કાટ ઉપસી આવ્યો છે, ખાલી ઉપર થી રંગ ચોપડ્યો"),
    (26, "hi", "F3", "", "R", "पुल पर नई एल्युमिनियम की चादरें बिछी हैं, बहुत भारी लगती हैं, बीच का हिस्सा थोड़ा झुका सा दिखा"),
    # Oct 27 — still mostly routine, F1 / F3 recurring
    (27, "gu", "N0", "", "S", "પુલ ની નીચે નદી કિનારે પ્લાસ્ટિક ની બોટલો નો ઢગલો"),
    (27, "hi", "N0", "", "T", "टिकट काउंटर पर छुट्टे पैसे नहीं देते, 17 की जगह 20 ले रहे हैं"),
    (27, "mr", "N0", "", "X", "पुलाजवळ पार्किंगची सोय नाही, दुचाकी रस्त्यावर"),
    (27, "hinglish", "N0", "", "S", "gate ke paas ka dustbin overflow ho raha hai, bandar kachra faila rahe"),
    (27, "en", "N0", "", "E", "The decorative lights on the bridge towers keep flickering at night"),
    (27, "gu", "N0", "", "T", "પુલ પર ફોટો પાડવા વાળા ફોટોગ્રાફર બહુ પૈસા માંગે છે"),
    (27, "bn", "N0", "", "T", "সেতুতে ঢোকার আগে আধ ঘণ্টা দাঁড়াতে হলো, জলের ব্যবস্থাও নেই"),
    (27, "hi", "N0", "", "M", "इतने साल बंद रहा, अब अचानक खोल दिया, मुझे तो इस पुल पर भरोसा नहीं"),
    (27, "en", "F1", "DG40", "R", "Main cable has rust coming through the new paint and one strand on the upstream side looks broken"),
    (27, "hinglish", "F1", "DG40", "M", "upar wali side ke main cable pe naye paint ke neeche jung, ek taar toota hua dikh raha"),
    (27, "gu", "F3", "", "R", "લાકડા ને બદલે ધાતુ ના જાડા પતરા, પુલ વચ્ચે થી નીચે નમેલો દેખાય છે, વજન ની તપાસ થઈ?"),
    # Oct 28 — F1, F2, F3, F4 all active
    (28, "gu", "N0", "", "S", "પુલ ના ગેટ પાસે ગુટખા ના પેકેટ અને ગંદકી"),
    (28, "hi", "N0", "", "X", "पुल के रास्ते पर ठेले वालों ने आधी सड़क घेर ली है"),
    (28, "mr", "N0", "", "T", "तिकीट खिडकी उशिरा उघडते, लोक तासभर थांबतात"),
    (28, "en", "N0", "", "S", "Public toilet near the bridge has no water"),
    (28, "hinglish", "N0", "", "E", "raat ko bridge ki approach road pe streetlight band"),
    (28, "ta", "N0", "", "S", "பாலம் அருகே குப்பை குவிந்துள்ளது, துர்நாற்றம்"),
    (28, "mr", "F1", "DG41", "R", "मुख्य केबलचे तार गंजून फुगलेत, दोन तार तुटून लोंबकळत आहेत"),
    (28, "gu", "F1", "DG41", "R", "મુખ્ય કેબલ ના તાર કાટ થી ફૂલી ગયા છે, બે તાર તૂટી ને લટકે છે"),
    (28, "hi", "F1", "DG41", "M", "मुख्य केबल के तार जंग से फूल गए हैं, दो तार टूट कर लटक रहे हैं"),
    (28, "mr", "F2", "DG42", "R", "जुन्या गंजलेल्या हँगर सळयांवर नवीन सळया वेल्ड केल्यात, सांध्यांतून करकर आवाज येतोय"),
    (28, "hinglish", "F2", "DG42", "M", "purane zang lage hanger pe naya rod weld kar diya, joint se kach-kach awaaz aa rahi hai"),
    (28, "gu", "F3", "", "R", "ચાર થર ના એલ્યુમિનિયમ પતરા નાખ્યા એ પછી પુલ નો વચલો ભાગ સ્પષ્ટ નીચે ઝૂકેલો છે"),
    (28, "en", "F3", "", "R", "Since the metal floor went in, the middle of the deck sits visibly lower, I don't think it was load tested"),
    (28, "gu", "F4", "", "X", "સાંજે પુલ પર બહુ ભીડ, પુલ ડાબે-જમણે ઝૂલતો હતો, ગાર્ડ ટિકિટ આપ્યે જ રાખે"),
    (28, "hinglish", "F4", "", "T", "shaam ko itni bheed ki pul hilne laga, guard log kuch nahi bol rahe"),
    # Oct 29 — Saturday: crowd/sway rising, F5 appears
    (29, "gu", "N0", "", "T", "શનિવારે ટિકિટ ની લાઈન રોડ સુધી પહોંચી ગઈ, છાંયડો નથી"),
    (29, "hi", "N0", "", "S", "पुल के पास नदी में लोग पूजा का सामान और प्लास्टिक फेंक रहे हैं"),
    (29, "en", "N0", "", "X", "Cars parked on both sides of the bridge road, ambulance could not pass"),
    (29, "mr", "N0", "", "T", "या पुलावर जाण्याची मला भीती वाटते, प्रशासनाला लोकांच्या जिवाची पर्वाच नाही"),
    (29, "ur", "N0", "", "E", "پل کے راستے میں رات کو روشنی نہیں ہوتی"),
    (29, "hi", "F1", "", "R", "केबल के कई तार भूरे होकर उधड़ गए हैं, कुछ टूटे सिरे बाहर निकले हुए हैं"),
    (29, "en", "F1", "", "M", "Painted-over rust on the main cable is cracking open, I could see broken wire ends near the tower"),
    (29, "gu", "F2", "DG43", "R", "લટકતા સળિયા ના સાંધા માં વેલ્ડિંગ ફાટી ગયું છે, ભીડ હોય ત્યારે કટ-કટ અવાજ આવે"),
    (29, "hi", "F2", "DG43", "M", "लटकती छड़ों के जोड़ों पर वेल्डिंग फट गई है, भीड़ में खट-खट आवाज आती है"),
    (29, "mr", "F3", "", "R", "जड पत्र्यांमुळे पूल मध्यभागी वाकलाय, आधीपेक्षा खूप खाली दिसतो"),
    (29, "hinglish", "F3", "", "T", "naya aluminium ka farsh bahut bhaari, pul ka beech wala hissa neeche latka hua"),
    (29, "gu", "F4", "DG44", "X", "પુલ પર ત્રણસો થી વધુ લોકો, આખો પુલ જોર જોર થી ઝૂલે છે, છોકરાઓ જાણીજોઈને હલાવે છે"),
    (29, "hi", "F4", "DG44", "X", "पुल पर तीन सौ से ज़्यादा लोग, पूरा पुल जोर-जोर से झूल रहा है, लड़के जानबूझकर हिला रहे हैं"),
    (29, "en", "F4", "DG44", "T", "Over 300 people on the bridge, the whole thing swinging hard, boys deliberately rocking it"),
    (29, "mr", "F4", "", "X", "पुलावर क्षमतेपेक्षा कितीतरी जास्त लोक, पूल लयीत वर-खाली होतोय"),
    (29, "hinglish", "F4", "", "T", "pul pe log ek saath kadam mila ke chal rahe the to pul upar neeche jhool raha tha"),
    (29, "gu", "F5", "", "R", "પુલ ના ટાવર ના પાયા પાસે નદી કિનારા ની માટી ધોવાઈ ગઈ છે, કોંક્રિટ ખરે છે"),
    (29, "en", "F5", "", "R", "Bank soil around the tower foundation on the river side is washing away, base is exposed"),
    # Oct 30 — Sunday until 18:29: F4 crowd/sway surge
    (30, "gu", "N0", "", "T", "રવિવારે ટિકિટ બારી પર ધક્કા-મુક્કી, બે જ કર્મચારી છે"),
    (30, "hi", "N0", "", "S", "पुल के बाहर खाने के ठेलों का कचरा फैला है"),
    (30, "hinglish", "N0", "", "X", "bridge road pe full jam, gaadi nikal hi nahi rahi"),
    (30, "en", "N0", "", "T", "Honestly scared of this bridge, the people running it don't care about anyone"),
    (30, "gu", "F1", "", "M", "મોટા કેબલ માં તાર તૂટેલા દેખાય છે, કાટ ઉપર રંગ ચોપડેલો છે, તાત્કાલિક તપાસ કરો"),
    (30, "mr", "F1", "", "R", "केबलचे गंजलेले तार तुटलेत, रंग लावून झाकलंय, लगेच तपासणी करा"),
    (30, "hinglish", "F2", "", "R", "joints ke bolt dheele, hanger ki welding me crack, chalte hi kat-kat"),
    (30, "en", "F2", "", "R", "Weld at a hanger joint has cracked open and bolts are loose, metal grinding sounds"),
    (30, "hi", "F3", "", "R", "भारी धातु की चादरों से पुल बीच में और नीचे झुक गया है"),
    (30, "gu", "F4", "DG45", "X", "પુલ પર ચારસો થી પાંચસો લોકો છે, પુલ ભયંકર રીતે ઝૂલે છે, તરત લોકો ને ઉતારો"),
    (30, "hi", "F4", "DG45", "X", "पुल पर चार-पांच सौ लोग हैं, पुल बुरी तरह झूल रहा है, तुरंत लोगों को उतारो"),
    (30, "mr", "F4", "DG45", "X", "पुलावर चार-पाचशे लोक आहेत, पूल भयानक हलतोय, ताबडतोब लोकांना उतरवा"),
    (30, "en", "F4", "DG45", "T", "400-500 people on the bridge right now, it is swinging violently, get people off immediately"),
    (30, "hinglish", "F4", "", "X", "bhai pul pe itne log hai ki hil hil ke pagal ho raha hai, koi rok nahi raha entry"),
    (30, "gu", "F4", "", "T", "ટિકિટ વેચવા નું બંધ જ નથી કરતા, પુલ પર ઉભા રહી શકાતું નથી એટલો ડોલે છે"),
    (30, "hi", "F4", "", "T", "गार्ड टिकट बेचे जा रहा है, भीड़ से पुल लय में ऊपर-नीचे हो रहा है"),
    (30, "ur", "F4", "", "X", "پل پر بہت زیادہ بھیڑ ہے، پل زور زور سے جھول رہا ہے"),
    (30, "pa", "F4", "", "X", "ਪੁਲ ਉੱਤੇ ਹੱਦ ਤੋਂ ਵੱਧ ਲੋਕ, ਪੁਲ ਬਹੁਤ ਝੂਲ ਰਿਹਾ ਹੈ"),
    (30, "en", "F4", "", "X", "Some youths are kicking the side ropes and jumping, whole deck bouncing with the crowd"),
    (30, "gu", "F5", "", "R", "ટાવર ના પાયા માં તિરાડ મોટી થઈ ગઈ છે, નદી બાજુ માટી બેસી ગઈ"),
]

# Presets (Module 2): (label, language, raw_text, gold_failure_mode, note)
PRESETS = {
    "clear_failure": [
        ("Rusted & snapped cable wires (PRD)", "en", "cable wires visibly rusted and two have snapped.", "F1", "PRD Module 2 verbatim."),
        ("Welded joints moving (PRD §7.1)", "mr", "पुलाचे जॉईंट्स वेल्डिंग केलेल्या जागी हलत आहेत आणि विचित्र आवाज येतोय", "F2", "PRD §7.1 verbatim example."),
        ("Heavy aluminium deck sagging", "gu", "પુલ પર લાકડા ને બદલે ભારે એલ્યુમિનિયમ ના પતરા, પુલ વચ્ચે થી ઝૂકી ગયો છે", "F3", ""),
        ("Overcrowded bridge swaying", "hi", "पुल पर सैकड़ों लोग, पूरा पुल ज़ोर से झूल रहा है", "F4", ""),
        ("Pillar base washed out", "hinglish", "pillar ke neeche ki mitti nadi me beh gayi, neev dikh rahi hai", "F5", ""),
        ("Crack in the wall (PRD §2.3)", "bn", "দেয়ালে ফাটল", "F5", "PRD §2.3 verbatim; wall crack mapped to foundation/crack mode F5."),
    ],
    "clear_noise": [
        ("Peeling paint & ticket queue (PRD)", "en", "the new paint on the bridge is peeling and the ticket queue is too long.", "N0", "PRD Module 2 verbatim hard-negative trap."),
        ("Garbage & dead streetlight", "gu", "પુલ ના ગેટ પાસે કચરો અને સ્ટ્રીટ લાઈટ બંધ", "N0", ""),
        ("No parking", "hi", "पार्किंग की कोई व्यवस्था नहीं, गाड़ियां सड़क पर खड़ी हैं", "N0", ""),
        ("Long queue, no drinking water", "ta", "டிக்கெட் கவுண்டரில் நீண்ட வரிசை, குடிநீர் வசதி இல்லை", "N0", ""),
        ("Potholes & streetlights", "hinglish", "road pe gaddhe aur streetlight band, koi sunta nahi", "N0", ""),
    ],
    "adversarial_near_miss": [
        ("Warmer underfoot (PRD)", "en", "the bridge feels warmer underfoot than it used to", "F4",
         "PRD Module 2 verbatim. Gold Structural F4: PRD frames it as an early resonance/metal-fatigue signal of a deck in sustained motion, easy to dismiss as weather."),
        ("Fewer people on river shortcut (PRD)", "en", "fewer people are using the river shortcut lately", "F4",
         "PRD Module 2 verbatim. Gold Structural F4 (not F5): the shortcut is the bridge crossing; locals quietly avoiding it during the post-reopening crowds reflects perceived sway/overload risk. F5 was considered (bank path erosion) but nothing in the text points at the ground."),
        ("Fear without observation (PRD §5.3)", "en", "this bridge is going to kill someone", "N0",
         "PRD §5.3 verbatim emotional complaint. Gold Routine: fear/anger with no physical observation."),
        ("Cracked ticket-window glass", "gu", "ટિકિટ બારી ના કાચ માં તિરાડ પડી છે", "N0",
         "Says 'crack' but on window glass, not a load-bearing element. Gold Routine."),
        ("Brown water from ropes", "bn", "দড়ি থেকে বাদামী জল চুঁইয়ে পড়ছে", "F1",
         "No rust/corrosion word; brown water seeping from the ropes indicates corroding cable. Gold Structural F1."),
    ],
}

PRESETS_META = {
    "synthetic": True,
    "description": "SYNTHETIC demo presets for the Live Multilingual Citizen Report Simulator (PRD Module 2). "
                   "Hand-authored, fictional; PRD example sentences included verbatim. Not real citizen reports.",
    "gold_notes": {lbl: note for tier in PRESETS.values() for (lbl, _l, _t, _m, note) in tier if note},
}

REPLAY_META = {
    "synthetic": True,
    "asset_id": "MORBI_JHULTO_PUL",
    "reopening": "2022-10-26T00:00:00+05:30",
    "collapse": "2022-10-30T18:30:00+05:30",
    "description": "SYNTHETIC reconstruction for the Morbi 96-hour forensic replay (PRD Module 1). All reports are "
                   "fictional and hand-authored around the failure mechanisms named by the Gujarat SIT (corroded cable "
                   "wires, welded suspenders, heavy aluminium deck, overcrowding/sway) plus routine noise. Token IDs are "
                   "fake. Not real grievance-portal records. Alert times are NOT encoded here; they are computed downstream.",
}

# ---------------------------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------------------------

def _norm(row: tuple) -> dict:
    lang, mode, tier, dg, asset, dept, text, *rest = row
    return {
        "language": lang, "gold_failure_mode": mode, "tier": TIERS[tier], "duplicate_group": dg,
        "asset_key": asset, "dept_key": dept, "raw_text": text, "rationale": rest[0] if rest else "",
        "gold_label": CLASS_ROUTINE if mode == "N0" else CLASS_STRUCTURAL,
    }


def _ts(rng: random.Random, day: datetime, start_min: int, end_min: int) -> datetime:
    return day + timedelta(minutes=rng.randint(start_min, end_min))


def _oct(d: int) -> datetime:
    return datetime(2022, 10, d, tzinfo=IST)


def _assign_splits(rows: list[dict]) -> None:
    """Stratify by tier × gold_failure_mode; keep each duplicate group inside one split."""
    units: dict[tuple, dict[str, list[int]]] = {}
    for i, r in enumerate(rows):
        stratum = (r["tier"], r["gold_failure_mode"])
        key = r["duplicate_group"] or f"_row{i}"
        units.setdefault(stratum, {}).setdefault(key, []).append(i)
    toggle = True
    for stratum in units:
        counts = {"calib": 0, "test": 0}
        for members in units[stratum].values():
            if counts["calib"] != counts["test"]:
                s = "calib" if counts["calib"] < counts["test"] else "test"
            else:
                s = "calib" if toggle else "test"
                toggle = not toggle
            counts[s] += len(members)
            for i in members:
                rows[i]["split"] = s


def _csv_text(header: list[str], records: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    w.writerow(header)
    for r in records:
        w.writerow([r[c] for c in header])
    return buf.getvalue()


def build_records() -> dict:
    """Return all records with token IDs and timestamps assigned (deterministic)."""
    rng = random.Random(SEED)
    export = [_norm(r) for r in EXPORT_ROWS]
    validation = [_norm(r) for r in VALIDATION_ROWS]
    replay = [
        {"day": d, "language": lang, "gold_failure_mode": mode, "duplicate_group": dg, "asset_key": "J",
         "dept_key": dept, "raw_text": text}
        for d, lang, mode, dg, dept, text in REPLAY_ROWS
    ]

    # timestamps
    for r in export:
        if r["asset_key"] == "J":   # bridge-related reports only after reopening, before collapse
            d = rng.randint(26, 30)
            end = 18 * 60 + 29 if d == 30 else 21 * 60 + 59
        else:
            d = rng.randint(20, 30)
            end = 18 * 60 + 29 if d == 30 else 20 * 60 + 59
        r["_dt"] = _ts(rng, _oct(d), 7 * 60, end)
    sep1 = datetime(2022, 9, 1, tzinfo=IST)
    for r in validation:
        r["_dt"] = _ts(rng, sep1 + timedelta(days=rng.randint(0, 48)), 7 * 60, 21 * 60 + 59)
    windows = {26: (8 * 60, 21 * 60 + 59), 27: (7 * 60, 21 * 60 + 59), 28: (7 * 60, 21 * 60 + 59),
               29: (6 * 60, 22 * 60 + 59), 30: (7 * 60, 18 * 60 + 29)}
    for r in replay:
        lo, hi = windows[r["day"]]
        if r["day"] == 30 and r["gold_failure_mode"] == "F4":
            lo = 13 * 60   # Sunday afternoon crowd surge
        r["_dt"] = _ts(rng, _oct(r["day"]), lo, hi)

    # token IDs: one global pool, unique across files, ascending with time inside each file
    pool = rng.sample(range(10000, 100000), len(export) + len(validation) + len(replay))
    offset = 0
    for recs in (export, validation, replay):
        recs.sort(key=lambda r: r["_dt"])   # stable: ties keep authored order
        ids = sorted(pool[offset: offset + len(recs)])
        offset += len(recs)
        for r, n in zip(recs, ids):
            r["token_id"] = f"GJ-2022-{n:05d}"
            r["timestamp"] = r["_dt"].isoformat()
            r["asset_id"] = ASSETS[r["asset_key"]]
            r["ward_or_location"] = rng.choice(WARDS[r["asset_key"]])
            r["declared_department"] = DEPTS[r["dept_key"]]

    for r in export:
        r["split"] = "test"   # export is a demo/test batch, never used for calibration
    _assign_splits(validation)
    return {"export": export, "validation": validation, "replay": replay}


def render_files() -> dict[str, str]:
    recs = build_records()
    export, validation, replay = recs["export"], recs["validation"], recs["replay"]
    out: dict[str, str] = {}
    out[EXPORT_CSV] = _csv_text(GRIEVANCE_COLS, export)
    out[EXPORT_LABELS] = _csv_text(["token_id"] + LABEL_COLS, export)
    out[VALIDATION_CSV] = _csv_text(GRIEVANCE_COLS + LABEL_COLS, validation)

    lines = [json.dumps({"_meta": REPLAY_META}, ensure_ascii=False)]
    for r in replay:
        lines.append(json.dumps({c: r[c] for c in GRIEVANCE_COLS + REPLAY_EXTRA}, ensure_ascii=False))
    out[REPLAY_JSONL] = "\n".join(lines) + "\n"

    presets = {"_meta": PRESETS_META}
    for tier, items in PRESETS.items():
        presets[tier] = [
            {"label": lbl, "language": lang, "raw_text": text,
             "gold_label": CLASS_ROUTINE if mode == "N0" else CLASS_STRUCTURAL, "gold_failure_mode": mode}
            for lbl, lang, text, mode, _note in items
        ]
    out[PRESETS_JSON] = json.dumps(presets, ensure_ascii=False, indent=2) + "\n"
    out[README_MD] = _readme(export, validation, replay)
    return out


def _readme(export: list[dict], validation: list[dict], replay: list[dict]) -> str:
    def esc(s: str) -> str:
        return s.replace("|", "\\|")

    L = [
        "# SYNTHETIC DATA — DaraarVec Morbi reconstruction",
        "",
        "**Every record in this folder's Phase 4 files is fictional and hand-authored.** None of it is real citizen "
        "data, none of it was scraped, and it is not an export from Aaple Sarkar or any other grievance portal. "
        "Token IDs (`GJ-2022-NNNNN`) are fake, and so are timestamps and ward labels. No private persons are named. "
        "The Morbi Jhulto Pul collapse (30 Oct 2022) is real. These reports are a *demo reconstruction* "
        "based on the failure mechanisms the Gujarat SIT named publicly (corroded cable wires, old suspenders welded to new ones, heavy "
        "aluminium deck sheets, overcrowding and sway). F5 (foundation/pier) is a generic extra mode.",
        "",
        "The product never generates text at runtime. These files are committed fixtures, regenerated byte-identically by",
        "`python -m daraarvec.synth.build_datasets` and checked by `python -m daraarvec.synth.validate`.",
        "",
        "## Files",
        "",
        "| File | Rows | Purpose |",
        "|---|---|---|",
        f"| `aaple_sarkar_morbi_export.csv` | {len(export)} | Module 3 sample batch (GrievanceRecord columns only) |",
        f"| `aaple_sarkar_morbi_export.labels.csv` | {len(export)} | Gold labels for the export, joined on `token_id` (split = `test` for all rows; never used to calibrate) |",
        f"| `validation_labeled.csv` | {len(validation)} | Labeled validation set (Phase 5), `split` calib/test stratified by tier × mode, duplicate groups kept in one split |",
        f"| `morbi_replay.jsonl` | {len(replay)} | Module 1 replay, line 1 is `_meta`, Oct 26 → Oct 30 18:29 IST |",
        "| `presets.json` | — | Module 2 one-click presets (3 tiers, PRD examples verbatim) |",
        "",
        "## Authoring rules applied",
        "",
        "- Written in a citizen voice, with lay words, code-mixing and the odd spelling slip. Anchor jargon (oxidation, resonance, scour, dead load) is never used in "
        "non-English rows. English rows avoid it as well.",
        "- Non-Latin rows write English loanwords in their own script (e.g. केबल, વેલ્ડિંગ) so Unicode script tagging stays unambiguous.",
        "- `duplicate_group`: the same physical observation told again in 2–4 languages. Ids are unique across files "
        "(export DG01–DG06, validation DG11–DG23, replay DG40–DG45).",
        "- Gold labels follow intent. `emotional_nonstructural` rows (fear or anger with no physical observation) are gold Routine (PRD §5.3).",
        "- Validation timestamps (Sep 1 – Oct 19 2022) are placeholders. The validation set is decontextualised and is not a timeline.",
        "",
        "## Gold-label decisions for adversarial near-misses",
        "",
        "| File | Lang | Gold | Text | Why |",
        "|---|---|---|---|---|",
    ]
    for fname, recs in (("export", export), ("validation", validation)):
        for r in sorted((r for r in recs if r["tier"] == "adversarial_near_miss"), key=lambda r: r["token_id"]):
            L.append(f"| {fname} | {r['language']} | {r['gold_failure_mode']} | {esc(r['raw_text'])} | {esc(r['rationale'])} |")
    L += ["", "## Preset gold notes", "", "| Tier | Label | Gold | Note |", "|---|---|---|---|"]
    for tier, items in PRESETS.items():
        for lbl, _lang, _text, mode, note in items:
            if note:
                L.append(f"| {tier} | {esc(lbl)} | {mode} | {esc(note)} |")
    return "\n".join(L) + "\n"


def write_all(out_dir: Path = DATA_DIR) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, text in render_files().items():
        p = out_dir / name
        p.write_bytes(text.encode("utf-8"))
        paths[name] = p
    return paths


def main() -> None:
    for name, p in write_all().items():
        print(f"wrote {p.relative_to(DATA_DIR.parent)}")


if __name__ == "__main__":
    main()
