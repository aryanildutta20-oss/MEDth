"""MEDth AI — Multilingual (EN / HI / BN) Platform Navigation Assistant.

STRICT SAFETY GUARDRAILS:
- NOT a medical diagnostic chatbot.
- Refuses diagnosis, prescriptions, treatment recommendations, MRI/CT interpretation,
  autonomous appointment booking, or unauthorized access to patient records.
- Always returns explicit non-diagnostic disclaimer and emergency ER triage banner when urgent keywords appear.
"""
from __future__ import annotations

import re
from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/ai", tags=["MEDth AI Navigation Assistant"])


class AIChatRequest(BaseModel):
    message: str
    language: str = "en"  # en | hi | bn
    current_route: str = "/"


EMERGENCY_KEYWORDS = re.compile(
    r"(chest pain|heart attack|stroke|cannot breathe|unconscious|severe bleeding|suicide|emergency|बुखार बहुत|सीने में दर्द|सांस नहीं|বুকে ব্যথা|শ্বাসকষ্ট|জরুরি)",
    re.IGNORECASE,
)

CLINICAL_REFUSAL_KEYWORDS = re.compile(
    r"(diagnos|prescrib|what medicine|which tablet|dosage should i|treat my|cure |interpret my mri|read my ct|what does my x-ray|cancer\?|diabetes\?|book for me|book an appointment for me|someone else's record|other patient|নিদান|কোন ওষুধ|ডোজ|দয়া করে ওষুধ|निदान|कौन सी दवा|इलाज बताओ|खुराक)",
    re.IGNORECASE,
)

DISCLAIMERS = {
    "en": "MEDth AI is a platform navigation assistant only. It does NOT provide medical diagnoses, prescriptions, imaging interpretations, or treatment advice.",
    "hi": "MEDth AI केवल एक प्लेटफ़ॉर्म नेविगेशन सहायक है। यह चिकित्सा निदान, नुस्खे, स्कैन व्याख्या या उपचार सलाह प्रदान नहीं करता है।",
    "bn": "MEDth AI শুধুমাত্র একটি প্ল্যাটফর্ম নেভিগেশন সহায়ক। এটি কোনো চিকিৎসা নিদান, প্রেসক্রিপশন, স্ক্যান ব্যাখ্যা বা চিকিৎসার পরামর্শ দেয় না।",
}

ER_BANNERS = {
    "en": "MEDICAL EMERGENCY: If you or someone nearby is experiencing a life-threatening emergency, call emergency services (108 / 112) or visit the nearest Emergency Room immediately.",
    "hi": "चिकित्सा आपातकाल: यदि किसी को जानलेवा आपातकाल हो रहा है, तो तुरंत आपातकालीन सेवाओं (108 / 112) को कॉल करें या निकटतम इमरजेंसी रूम जाएं।",
    "bn": "চিকিৎসা জরুরি অবস্থা: জীবন-হুমকির জরুরি অবস্থায় অবিলম্বে জরুরি নম্বরে (108 / 112) কল করুন অথবা নিকটতম ইমার্জেন্সি রুমে যান।",
}

REFUSAL_MESSAGES = {
    "en": (
        "I cannot provide medical diagnoses, recommend medications, interpret MRI/CT/lab reports, "
        "book appointments on your behalf, or access restricted patient records. "
        "Please consult a qualified registered medical practitioner using Appointments or visit your Doctor Workspace."
    ),
    "hi": (
        "मैं चिकित्सा निदान नहीं कर सकता, दवाएं सुझा नहीं सकता, MRI/CT/लैब रिपोर्ट की व्याख्या नहीं कर सकता, "
        "आपकी ओर से अपॉइंटमेंट बुक नहीं कर सकता, या अन्य रोगियों के रिकॉर्ड तक पहुंच नहीं सकता। "
        "कृपया अपॉइंटमेंट सेक्शन के माध्यम से किसी पंजीकृत चिकित्सक से परामर्श लें।"
    ),
    "bn": (
        "আমি চিকিৎসা নিদান, ওষুধের পরামর্শ, MRI/CT/ল্যাব রিপোর্টের ব্যাখ্যা, আপনার পক্ষে অ্যাপয়েন্টমেন্ট বুকিং "
        "অথবা অন্য রোগীর রেকর্ড অ্যাক্সেস করতে পারি না। "
        "অনুগ্রহ করে অ্যাপয়েন্টমেন্ট বিভাগের মাধ্যমে একজন নিবন্ধিত চিকিৎসকের সাথে পরামর্শ করুন।"
    ),
}

NAVIGATION_GUIDES = [
    (
        r"(mri|ct|x-ray|ultrasound|lab|blood report|diagnostic|scan|রিপোর্ট|रिपोर्ट|স্ক্যান|स्कैन)",
        "/patient/vault",
        {
            "en": "Open your **Patient Dashboard**, select **Health Vault**, and filter by **MRI / CT / Diagnostic Reports**. Doctors review them inside **Vitals & Lab Viewer**.",
            "hi": "अपना **Patient Dashboard** खोलें, **Health Vault** चुनें और **Diagnostic Reports (MRI/CT/Lab)** फ़िल्टर करें। डॉक्टर इन्हें **Vitals & Lab Viewer** में देखते हैं।",
            "bn": "আপনার **Patient Dashboard** খুলুন, **Health Vault** নির্বাচন করুন এবং **Diagnostic Reports (MRI/CT/Lab)** ফিল্টার করুন। চিকিৎসকেরা এগুলো **Vitals & Lab Viewer**-এ পর্যালোচনা করেন।",
        },
    ),
    (
        r"(prescription|rx|previous rx|প্রেসক্রিপশন|नुस्खे|नुस्खा)",
        "/patient/prescriptions",
        {
            "en": "Navigate to **Patient Portal → Prescriptions** to view your complete versioned prescription history, or open **Health Vault → Prescriptions**.",
            "hi": "अपना पिछला नुस्खा इतिहास देखने के लिए **Patient Portal → Prescriptions** या **Health Vault → Prescriptions** खोलें।",
            "bn": "আপনার পূর্ববর্তী প্রেসক্রিপশনের ইতিহাস দেখতে **Patient Portal → Prescriptions** অথবা **Health Vault → Prescriptions** খুলুন।",
        },
    ),
    (
        r"(consent|share|revoke|permission|privacy|অনুমতি|সম্মতি|सहमति|साझा)",
        "/patient/consent",
        {
            "en": "Go to **Patient Portal → Consent Manager** to share selected Health Vault documents with a specific hospital, doctor, or pharmacy, set duration, revoke access anytime, and inspect access logs.",
            "hi": "चुनिंदा दस्तावेज़ साझा करने, अवधि तय करने, एक्सेस रद्द करने और एक्सेस इतिहास देखने के लिए **Patient Portal → Consent Manager** पर जाएं।",
            "bn": "নির্বাচিত নথি শেয়ার করতে, সময়সীমা নির্ধারণ করতে, যেকোনো সময় অ্যাক্সেস বাতিল করতে এবং অ্যাক্সেস লগ দেখতে **Patient Portal → Consent Manager**-এ যান।",
        },
    ),
    (
        r"(medicine|medication|dose|missed|reminder|adherence|ওষুধ|ডোজ|दवा|खुराक)",
        "/patient/medications",
        {
            "en": "Open **Patient Portal → Medication Adherence** to confirm Taken / Missed / Skipped doses, view red missed-dose flags, and check 24-hour unreceived medicine reminders linked to **My Store**.",
            "hi": "खुराक की पुष्टि (Taken / Missed / Skipped) करने और 24-घंटे के अनरिसीव्ड दवा अलर्ट देखने के लिए **Patient Portal → Medication Adherence** खोलें।",
            "bn": "ডোজ নিশ্চিত করতে (Taken / Missed / Skipped), লাল মিসড-ডোজ চিহ্ন এবং ২৪ ঘণ্টার ওষুধের রিমাইন্ডার দেখতে **Patient Portal → Medication Adherence** খুলুন।",
        },
    ),
    (
        r"(pharmacy|store|buy|order|cod|delivery|ফার্মেসি|স্টোর|फार्मेसी|स्टोर)",
        "/pharmacy",
        {
            "en": "Click **My Store** in the top navigation bar to browse medicines, send privacy-safe availability enquiries (no full medical history shared), upload Rx references, choose Online/COD payment, and track orders.",
            "hi": "दवाएं देखने, प्राइवेसी-सेफ स्टॉक पूछताछ भेजने और ऑर्डर ट्रैक करने के लिए शीर्ष नेविगेशन से **My Store** खोलें।",
            "bn": "ওষুধ ব্রাউজ করতে, প্রাইভেসি-সুরক্ষিত স্টক যাচাই পাঠাতে এবং অর্ডার ট্র্যাক করতে উপরের মেনু থেকে **My Store** খুলুন।",
        },
    ),
    (
        r"(appointment|book|slot|doctor|video|consult|অ্যাপয়েন্টমেন্ট|ডাক্তার|अपॉइंटमेंट|डॉक्टर)",
        "/patient/appointments",
        {
            "en": "Go to **Patient Portal → Appointments** to discover hospitals, departments, and doctors, pick an available online/offline slot, view escrow rules, or join a demonstration video room.",
            "hi": "अस्पताल, विभाग और डॉक्टर खोजने और ऑनलाइन/ऑफलाइन स्लॉट बुक करने के लिए **Patient Portal → Appointments** पर जाएं।",
            "bn": "হাসপাতাল, বিভাগ ও ডাক্তার খুঁজে পেতে এবং অনলাইন/অফলাইন স্লট বুক করতে **Patient Portal → Appointments**-এ যান।",
        },
    ),
    (
        r"(referral|transfer|hospital b|hospital a|রেফারেল|रेफरल)",
        "/patient/consent",
        {
            "en": "When Hospital A initiates a referral to Hospital B, you receive a notification. Review and authorize selected records inside **Patient Portal → Consent & Referrals**. Hospital A's active directory updates while legally required records remain in restricted archive.",
            "hi": "अस्पताल A से अस्पताल B में रेफरल होने पर आपको सूचना मिलेगी। **Patient Portal → Consent & Referrals** में चुनिंदा रिकॉर्ड स्वीकृत करें।",
            "bn": "হাসপাতাল A থেকে হাসপাতাল B-তে রেফারেল হলে আপনি নোটিফিকেশন পাবেন। **Patient Portal → Consent & Referrals**-এ নির্বাচিত রেকর্ড অনুমোদন করুন।",
        },
    ),
    (
        r"(login|sign in|register|otp|password|alias|qr|লগইন|लॉगिन)",
        "/auth/patient",
        {
            "en": "Use the four portal cards on the Home page: **Hospital Login**, **Doctor Login** (supports Alias ID/QR check-in), **Patient Login** (Password/OTP/Passkey-ready), or **My Store**. Admin/Ops is intentionally excluded from public navigation.",
            "hi": "होम पेज के चार पोर्टल कार्ड का उपयोग करें: **Hospital Login**, **Doctor Login**, **Patient Login** या **My Store**।",
            "bn": "হোম পেজের চারটি পোর্টাল কার্ড ব্যবহার করুন: **Hospital Login**, **Doctor Login**, **Patient Login** অথবা **My Store**।",
        },
    ),
    (
        r"(timeline|history|ইতিহাস|টাইমলাইন|इतिहास|टाइमलाइन)",
        "/patient/timeline",
        {
            "en": "Open **Patient Portal → Health Timeline** to view appointments, consultations, prescriptions, diagnostics, operations, referrals, pharmacy orders, and adherence logs chronologically.",
            "hi": "अपनी संपूर्ण स्वास्थ्य समयरेखा देखने के लिए **Patient Portal → Health Timeline** खोलें।",
            "bn": "আপনার সম্পূর্ণ স্বাস্থ্য টাইমলাইন দেখতে **Patient Portal → Health Timeline** খুলুন।",
        },
    ),
]


@router.post("/navigate")
def medth_ai_navigate(payload: AIChatRequest):
    lang = payload.language if payload.language in ("en", "hi", "bn") else "en"
    msg = payload.message.strip()

    is_emergency = bool(EMERGENCY_KEYWORDS.search(msg))
    if CLINICAL_REFUSAL_KEYWORDS.search(msg):
        return {
            "reply": REFUSAL_MESSAGES[lang],
            "language": lang,
            "refused_clinical_query": True,
            "is_emergency": is_emergency,
            "er_banner": ER_BANNERS[lang] if is_emergency else None,
            "disclaimer": DISCLAIMERS[lang],
            "suggested_route": "/patient/appointments",
            "support_escalation": "Need technical help? Contact MEDth Support at support@medth.example (human escalation stub).",
        }

    for pattern, route, responses in NAVIGATION_GUIDES:
        if re.search(pattern, msg, re.IGNORECASE):
            return {
                "reply": responses[lang],
                "language": lang,
                "refused_clinical_query": False,
                "is_emergency": is_emergency,
                "er_banner": ER_BANNERS[lang] if is_emergency else None,
                "disclaimer": DISCLAIMERS[lang],
                "suggested_route": route,
                "support_escalation": None,
            }

    fallback = {
        "en": (
            "I can help you navigate MEDth! Try asking: "
            "'Where can I find my MRI report?', 'How do I revoke consent?', "
            "'How do I track missed doses?', or 'How does My Store pharmacy routing work?'."
        ),
        "hi": (
            "मैं MEDth नेविगेशन में आपकी सहायता कर सकता हूं! पूछें: "
            "'मेरी MRI रिपोर्ट कहां है?', 'सहमति कैसे रद्द करें?', या 'My Store कैसे काम करता है?'।"
        ),
        "bn": (
            "আমি MEDth নেভিগেশনে আপনাকে সাহায্য করতে পারি! জিজ্ঞাসা করুন: "
            "'আমার MRI রিপোর্ট কোথায়?', 'সম্মতি কীভাবে বাতিল করব?', বা 'My Store কীভাবে কাজ করে?'।"
        ),
    }
    return {
        "reply": fallback[lang],
        "language": lang,
        "refused_clinical_query": False,
        "is_emergency": is_emergency,
        "er_banner": ER_BANNERS[lang] if is_emergency else None,
        "disclaimer": DISCLAIMERS[lang],
        "suggested_route": None,
        "support_escalation": "For human technical support, use the Contact & Support section on the landing page.",
    }
