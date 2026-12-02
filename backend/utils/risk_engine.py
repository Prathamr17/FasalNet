"""
FasalNet – Spoilage Risk Engine
Rule-based, modular design – swap `calculate_risk()` with an ML model later.

Risk levels:
  SAFE     → produce is within comfortable window
  RISKY    → approaching threshold; book storage soon
  CRITICAL → past threshold; immediate cold storage required
"""
from dataclasses import dataclass
from utils.i18n import normalize_language

# ── Crop-specific thresholds (days since harvest) ──────────────────────────
CROP_RULES: dict[str, dict] = {
    "tomato":       {"risky": 3,  "critical": 5,  "temp_sensitive": True},
    "leafy greens": {"risky": 2,  "critical": 3,  "temp_sensitive": True},
    "spinach":      {"risky": 2,  "critical": 3,  "temp_sensitive": True},
    "onion":        {"risky": 30, "critical": 60, "temp_sensitive": False},
    "potato":       {"risky": 20, "critical": 45, "temp_sensitive": False},
    "mango":        {"risky": 5,  "critical": 8,  "temp_sensitive": True},
    "banana":       {"risky": 4,  "critical": 6,  "temp_sensitive": True},
    "grapes":       {"risky": 7,  "critical": 14, "temp_sensitive": True},
    "cauliflower":  {"risky": 4,  "critical": 7,  "temp_sensitive": True},
    "rice":         {"risky": 30, "critical": 60, "temp_sensitive": False},
    "wheat":        {"risky": 45, "critical": 90, "temp_sensitive": False},
    "maize":        {"risky": 20, "critical": 40, "temp_sensitive": False},
    # fallback
    "default":      {"risky": 15, "critical": 30, "temp_sensitive": False},
}


@dataclass
class RiskResult:
    risk_level:       str          # SAFE | RISKY | CRITICAL
    risk_score:       int          # 0–100
    days_until_risky: int
    days_until_critical: int
    temp_sensitive:   bool
    recommendations:  list[str]


def calculate_risk(
    crop_type: str,
    harvest_age_days: int,
    weather_temp_celsius: float | None = None,
    travel_delay_hours: int = 0,
    language: str = "en",
) -> RiskResult:
    """
    Primary risk calculation function.
    Modular: replace the body with an ML inference call without changing the signature.
    """
    key = crop_type.lower().strip()
    rules = CROP_RULES.get(key, CROP_RULES["default"])

    # Base score proportional to how close we are to the critical threshold
    base_score = (harvest_age_days / rules["critical"]) * 80

    # Penalise travel delay (adds urgency)
    if travel_delay_hours > 0:
        base_score += (travel_delay_hours / 24) * 10

    # Extra penalty for temperature-sensitive crops in hot weather
    if rules["temp_sensitive"] and weather_temp_celsius and weather_temp_celsius > 30:
        base_score += (weather_temp_celsius - 30) * 1.5

    risk_score = min(100, int(base_score))

    # Determine level
    if harvest_age_days >= rules["critical"]:
        level = "CRITICAL"
    elif harvest_age_days >= rules["risky"]:
        level = "RISKY"
    else:
        level = "SAFE"

    days_to_risky    = max(0, rules["risky"]    - harvest_age_days)
    days_to_critical = max(0, rules["critical"] - harvest_age_days)

    recs = _recommendations(level, crop_type, harvest_age_days, days_to_critical, language=language)

    return RiskResult(
        risk_level=level,
        risk_score=risk_score,
        days_until_risky=days_to_risky,
        days_until_critical=days_to_critical,
        temp_sensitive=rules["temp_sensitive"],
        recommendations=recs,
    )


_CROP_LABELS = {
    "hi": {
        "tomato": "टमाटर", "leafy greens": "पत्तेदार सब्जियां", "spinach": "पालक",
        "onion": "प्याज", "potato": "आलू", "mango": "आम", "banana": "केला",
        "grapes": "अंगूर", "cauliflower": "फूलगोभी", "rice": "चावल", "wheat": "गेहूं", "maize": "मक्का",
    },
    "mr": {
        "tomato": "टोमॅटो", "leafy greens": "पालेभाज्या", "spinach": "पालक",
        "onion": "कांदा", "potato": "बटाटा", "mango": "आंबा", "banana": "केळी",
        "grapes": "द्राक्षे", "cauliflower": "फ्लॉवर", "rice": "तांदूळ", "wheat": "गहू", "maize": "मका",
    },
}


def _recommendations(level: str, crop: str, age: int, days_left: int, language: str = "en") -> list[str]:
    lang = normalize_language(language, "en")
    crop_label = _CROP_LABELS.get(lang, {}).get(crop.lower().strip(), crop.title())

    if lang == "hi":
        if level == "CRITICAL":
            return [
                f"⚠️ तत्काल ध्यान दें: {age} दिनों से कटा {crop_label} सुरक्षित भंडारण सीमा पार कर चुका है।",
                "तुरंत नज़दीकी कोल्ड स्टोरेज सुविधा से संपर्क करें।",
                "हर घंटे की देरी से खराब होने का जोखिम और कीमत में नुकसान बढ़ता है।",
            ]
        if level == "RISKY":
            return [
                f"अधिक नुकसान से बचने के लिए {days_left} दिनों के भीतर कोल्ड स्टोरेज बुक करें।",
                "बेहतर दाम के लिए भंडारण से पहले उपज की छंटाई और ग्रेडिंग करें।",
                "दरों की तुलना करें — सही सुविधा चुनने के लिए अभी समय है।",
            ]
        return [
            "उपज सुरक्षित सीमा के भीतर है। आराम से भंडारण दरों की तुलना करें।",
            "अभी बुकिंग करने से कम शुल्क पर क्षमता सुरक्षित हो जाएगी।",
            f"जोखिम क्षेत्र में प्रवेश करने से पहले आपके पास लगभग {days_left} दिन हैं।",
        ]

    if lang == "mr":
        if level == "CRITICAL":
            return [
                f"⚠️ तातडीची सूचना: {age} दिवसांपूर्वी काढलेला {crop_label} सुरक्षित साठवणूक मर्यादेपलीकडे गेला आहे.",
                "जवळच्या शीतगृहाशी (कोल्ड स्टोरेज) त्वरित संपर्क साधा.",
                "प्रत्येक तासाच्या विलंबाने नासाडीचा धोका आणि भाव नुकसान वाढते.",
            ]
        if level == "RISKY":
            return [
                f"मोठे नुकसान टाळण्यासाठी {days_left} दिवसांच्या आत कोल्ड स्टोरेज बुक करा.",
                "चांगल्या दरासाठी साठवणुकीपूर्वी मालाची प्रतवारी (ग्रेडिंग) करा.",
                "दरांची तुलना करा — योग्य शीतगृह निवडण्यासाठी तुमच्याकडे अजून वेळ आहे.",
            ]
        return [
            "माल सुरक्षित मर्यादेत आहे. निवांतपणे साठवणूक दरांची तुलना करा.",
            "आताच बुकिंग केल्यास कमी दरात शीतगृह क्षमता राखून ठेवता येईल.",
            f"धोकादायक टप्प्यात जाण्यापूर्वी तुमच्याकडे सुमारे {days_left} दिवस आहेत.",
        ]

    if level == "CRITICAL":
        return [
            f"⚠️ URGENT: {crop.title()} at {age} days exceeds safe storage threshold.",
            "Contact the nearest cold storage facility immediately.",
            "Every hour of delay increases spoilage risk and price loss.",
        ]
    if level == "RISKY":
        return [
            f"Book cold storage within {days_left} days to prevent critical loss.",
            "Pre-sort and grade your produce before storage for better returns.",
            "Compare rates — you still have time to choose the best facility.",
        ]
    return [
        "Produce is within safe limits. Take time to compare storage rates.",
        "Booking now secures capacity at a lower urgency premium.",
        f"You have approximately {days_left} days before entering the risky zone.",
    ]
