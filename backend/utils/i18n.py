"""
utils/i18n.py — Centralized Multilingual Helper for FasalNet Backend
Supports: English ('en'), Hindi ('hi'), Marathi ('mr').
Provides strict language normalization, request resolution, and
translation of API errors, validation messages, statuses, and templates.
"""
import re
from typing import Any, Dict, Optional, Tuple

SUPPORTED_LANGUAGES = ("en", "hi", "mr")

_ALIASES = {
    "en": "en",
    "eng": "en",
    "english": "en",
    "hi": "hi",
    "hin": "hi",
    "hindi": "hi",
    "हि": "hi",
    "हिंदी": "hi",
    "हिन्दी": "hi",
    "mr": "mr",
    "mar": "mr",
    "marathi": "mr",
    "मरा": "mr",
    "मराठी": "mr",
}

LANGUAGE_META = {
    "en": {
        "code": "en",
        "name": "English",
        "native": "English",
        "locale": "en-IN",
    },
    "hi": {
        "code": "hi",
        "name": "Hindi",
        "native": "हिन्दी",
        "locale": "hi-IN",
    },
    "mr": {
        "code": "mr",
        "name": "Marathi",
        "native": "मराठी",
        "locale": "mr-IN",
    },
}


def normalize_language(raw: Any, fallback: str = "en") -> str:
    """Normalize any language tag/name into 'en', 'hi', or 'mr'."""
    if not raw or not isinstance(raw, str):
        return fallback
    val = raw.strip().lower()
    if val in _ALIASES:
        return _ALIASES[val]
    # Handle BCP-47 tags such as 'hi-IN', 'mr-IN', 'en-US'
    primary = re.split(r"[-_;,\s]", val)[0]
    if primary in _ALIASES:
        return _ALIASES[primary]
    return fallback


def get_request_language(req=None, body: Optional[Dict[str, Any]] = None, default: str = "en") -> str:
    """Resolve and validate request language from payload, query params, or headers."""
    if req is None:
        try:
            from flask import request as flask_request
            req = flask_request
        except Exception:
            req = None

    if body and isinstance(body, dict):
        for key in ("language", "lang"):
            if body.get(key):
                return normalize_language(body.get(key), default)

    if req is not None:
        # 1. Explicit JSON body when available
        try:
            if req.is_json:
                json_body = req.get_json(silent=True)
                if isinstance(json_body, dict):
                    for key in ("language", "lang"):
                        if json_body.get(key):
                            return normalize_language(json_body.get(key), default)
        except Exception:
            pass

        # 2. Query parameters
        for key in ("language", "lang"):
            arg_val = req.args.get(key)
            if arg_val:
                return normalize_language(arg_val, default)

        # 3. Custom X-Language header
        x_lang = req.headers.get("X-Language")
        if x_lang:
            return normalize_language(x_lang, default)

        # 4. Accept-Language header (check ordered segments)
        accept = req.headers.get("Accept-Language", "")
        if accept:
            for part in accept.split(","):
                code = part.split(";")[0].strip()
                norm = normalize_language(code, "")
                if norm in SUPPORTED_LANGUAGES:
                    return norm

    return default


# ── Exact API error / status message translations ─────────────────────────────
EXACT_TRANSLATIONS: Dict[str, Dict[str, str]] = {
    # Auth & JWT
    "Name, phone, and password are required": {
        "hi": "नाम, फोन नंबर और पासवर्ड आवश्यक हैं",
        "mr": "नाव, फोन नंबर आणि पासवर्ड आवश्यक आहेत",
    },
    "Valid 10-digit phone number is required": {
        "hi": "मान्य 10-अंकीय फोन नंबर आवश्यक है",
        "mr": "वैध १०-अंकी फोन नंबर आवश्यक आहे",
    },
    "Password must be between 6 and 128 characters": {
        "hi": "पासवर्ड 6 से 128 अक्षरों के बीच होना चाहिए",
        "mr": "पासवर्ड ६ ते १२८ अक्षरांच्या दरम्यान असावा",
    },
    "Invalid signup role": {
        "hi": "अमान्य साइन-अप भूमिका",
        "mr": "अवैध साइन-अप भूमिका",
    },
    "Phone number already registered": {
        "hi": "यह फोन नंबर पहले से पंजीकृत है",
        "mr": "हा फोन नंबर आधीपासून नोंदणीकृत आहे",
    },
    "Email already registered": {
        "hi": "यह ईमेल पहले से पंजीकृत है",
        "mr": "हा ईमेल आधीपासून नोंदणीकृत आहे",
    },
    "Phone number or email already registered": {
        "hi": "फोन नंबर या ईमेल पहले से पंजीकृत है",
        "mr": "फोन नंबर किंवा ईमेल आधीपासून नोंदणीकृत आहे",
    },
    "Signup failed. Please try again.": {
        "hi": "साइन-अप विफल रहा। कृपया पुनः प्रयास करें।",
        "mr": "नोंदणी अयशस्वी झाली. कृपया पुन्हा प्रयत्न करा.",
    },
    "User creation failed": {
        "hi": "उपयोगकर्ता खाता बनाने में विफल रहा",
        "mr": "वापरकर्ता खाते तयार करण्यात अयशस्वी",
    },
    "Phone and password are required": {
        "hi": "फोन नंबर और पासवर्ड आवश्यक हैं",
        "mr": "फोन नंबर आणि पासवर्ड आवश्यक आहेत",
    },
    "Authentication service temporarily unavailable.": {
        "hi": "प्रमाणीकरण सेवा अस्थायी रूप से अनुपलब्ध है।",
        "mr": "प्रमाणीकरण सेवा तात्पुरती अनुपलब्ध आहे.",
    },
    "Invalid phone number or password": {
        "hi": "अमान्य फोन नंबर या पासवर्ड",
        "mr": "अवैध फोन नंबर किंवा पासवर्ड",
    },
    "Logged out": {
        "hi": "सफलतापूर्वक लॉग आउट हो गया",
        "mr": "यशस्वीरीत्या लॉग आउट झाले",
    },
    "Invalid authentication token.": {
        "hi": "अमान्य प्रमाणीकरण टोकन।",
        "mr": "अवैध प्रमाणीकरण टोकन.",
    },
    "Your session has expired. Please sign in again.": {
        "hi": "आपका सत्र समाप्त हो गया है। कृपया पुनः साइन इन करें।",
        "mr": "तुमचे सत्र संपले आहे. कृपया पुन्हा साइन इन करा.",
    },
    "Authentication required.": {
        "hi": "प्रमाणीकरण आवश्यक है। कृपया लॉगिन करें।",
        "mr": "प्रमाणीकरण आवश्यक आहे. कृपया लॉगिन करा.",
    },
    "Token has been revoked.": {
        "hi": "टोकन निरस्त कर दिया गया है। कृपया पुनः लॉगिन करें।",
        "mr": "टोकन रद्द करण्यात आले आहे. कृपया पुन्हा लॉगिन करा.",
    },
    "User not found": {
        "hi": "उपयोगकर्ता नहीं मिला",
        "mr": "वापरकर्ता सापडला नाही",
    },
    "id_token required": {
        "hi": "Google आईडी टोकन आवश्यक है",
        "mr": "Google आयडी टोकन आवश्यक आहे",
    },
    "Google sign-in is unavailable": {
        "hi": "Google साइन-इन अभी उपलब्ध नहीं है",
        "mr": "Google साइन-इन सध्या उपलब्ध नाही",
    },
    "Failed to verify Google token": {
        "hi": "Google टोकन सत्यापित करने में विफल",
        "mr": "Google टोकन सत्यापित करण्यात अयशस्वी",
    },
    "Invalid or expired Google token": {
        "hi": "अमान्य या समाप्त Google टोकन",
        "mr": "अवैध किंवा कालबाह्य Google टोकन",
    },
    "Token audience mismatch": {
        "hi": "Google टोकन क्लाइंट से मेल नहीं खाता",
        "mr": "Google टोकन क्लायंटशी जुळत नाही",
    },
    "Google email is not verified": {
        "hi": "Google ईमेल सत्यापित नहीं है",
        "mr": "Google ईमेल सत्यापित नाही",
    },
    "No email returned from Google token": {
        "hi": "Google टोकन से कोई ईमेल प्राप्त नहीं हुआ",
        "mr": "Google टोकनमधून ईमेल प्राप्त झाला नाही",
    },

    # OTP & Password Reset
    "Email is required": {
        "hi": "ईमेल आवश्यक है",
        "mr": "ईमेल आवश्यक आहे",
    },
    "Invalid purpose": {
        "hi": "अमान्य OTP उद्देश्य",
        "mr": "अवैध OTP उद्देश",
    },
    "If email exists, OTP will be sent": {
        "hi": "यदि ईमेल पंजीकृत है, तो OTP भेज दिया जाएगा",
        "mr": "जर ईमेल नोंदणीकृत असेल, तर OTP पाठवला जाईल",
    },
    "Failed to send OTP": {
        "hi": "OTP भेजने में विफल रहा",
        "mr": "OTP पाठवण्यात अयशस्वी",
    },
    "Email and OTP required": {
        "hi": "ईमेल और OTP आवश्यक हैं",
        "mr": "ईमेल आणि OTP आवश्यक आहेत",
    },
    "OTP verification failed": {
        "hi": "OTP सत्यापन विफल रहा",
        "mr": "OTP सत्यापन अयशस्वी झाले",
    },
    "Valid name and email are required": {
        "hi": "मान्य नाम और ईमेल आवश्यक हैं",
        "mr": "वैध नाव आणि ईमेल आवश्यक आहेत",
    },
    "Phone already registered": {
        "hi": "यह फोन नंबर पहले से पंजीकृत है",
        "mr": "हा फोन नंबर आधीपासून नोंदणीकृत आहे",
    },
    "Signup successful": {
        "hi": "पंजीकरण सफल रहा",
        "mr": "नोंदणी यशस्वी झाली",
    },
    "Signup failed": {
        "hi": "पंजीकरण विफल रहा",
        "mr": "नोंदणी अयशस्वी झाली",
    },
    "Email, OTP, and new password required": {
        "hi": "ईमेल, OTP और नया पासवर्ड आवश्यक हैं",
        "mr": "ईमेल, OTP आणि नवीन पासवर्ड आवश्यक आहेत",
    },
    "Password reset failed": {
        "hi": "पासवर्ड रीसेट विफल रहा",
        "mr": "पासवर्ड रीसेट अयशस्वी झाले",
    },
    "Invalid OTP purpose": {
        "hi": "अमान्य OTP उद्देश्य",
        "mr": "अवैध OTP उद्देश",
    },
    "Failed to generate OTP": {
        "hi": "OTP बनाने में विफल रहा",
        "mr": "OTP तयार करण्यात अयशस्वी",
    },
    "Failed to send OTP email": {
        "hi": "OTP ईमेल भेजने में विफल रहा",
        "mr": "OTP ईमेल पाठवण्यात अयशस्वी",
    },
    "OTP sent successfully": {
        "hi": "OTP सफलतापूर्वक भेजा गया",
        "mr": "OTP यशस्वीरीत्या पाठवला",
    },
    "No active OTP found": {
        "hi": "कोई सक्रिय OTP नहीं मिला",
        "mr": "कोणताही सक्रिय OTP आढळला नाही",
    },
    "OTP has expired": {
        "hi": "OTP की समयसीमा समाप्त हो गई है",
        "mr": "OTP ची मुदत संपली आहे",
    },
    "Too many failed attempts": {
        "hi": "बहुत अधिक असफल प्रयास हो चुके हैं",
        "mr": "खूप वेळा चुकीचा प्रयत्न झाला आहे",
    },
    "Invalid OTP": {
        "hi": "अमान्य OTP",
        "mr": "अवैध OTP",
    },
    "OTP verified successfully": {
        "hi": "OTP सफलतापूर्वक सत्यापित हो गया",
        "mr": "OTP यशस्वीरीत्या सत्यापित झाला",
    },
    "Password reset successful": {
        "hi": "पासवर्ड सफलतापूर्वक रीसेट हो गया",
        "mr": "पासवर्ड यशस्वीरीत्या रीसेट झाला",
    },
    "Password must be at least 6 characters": {
        "hi": "पासवर्ड कम से कम 6 अक्षरों का होना चाहिए",
        "mr": "पासवर्ड किमान ६ अक्षरांचा असावा",
    },
    "Password too long": {
        "hi": "पासवर्ड बहुत लंबा है",
        "mr": "पासवर्ड खूप लांब आहे",
    },

    # Settings
    "Name cannot be empty": {
        "hi": "नाम खाली नहीं हो सकता",
        "mr": "नाव रिकामे असू शकत नाही",
    },
    "Email already in use by another account": {
        "hi": "यह ईमेल किसी अन्य खाते में उपयोग हो रहा है",
        "mr": "हा ईमेल दुसऱ्या खात्यात वापरला जात आहे",
    },
    "Nothing to update": {
        "hi": "अपडेट करने के लिए कोई जानकारी नहीं दी गई",
        "mr": "अपडेट करण्यासाठी कोणतीही माहिती दिली नाही",
    },
    "Profile updated": {
        "hi": "प्रोफ़ाइल सफलतापूर्वक अपडेट हो गई",
        "mr": "प्रोफाइल यशस्वीरीत्या अपडेट झाले",
    },
    "current_password and new_password are required": {
        "hi": "वर्तमान पासवर्ड और नया पासवर्ड आवश्यक हैं",
        "mr": "सध्याचा पासवर्ड आणि नवीन पासवर्ड आवश्यक आहेत",
    },
    "Current password is incorrect": {
        "hi": "वर्तमान पासवर्ड गलत है",
        "mr": "सध्याचा पासवर्ड चुकीचा आहे",
    },
    "Password changed successfully": {
        "hi": "पासवर्ड सफलतापूर्वक बदल दिया गया",
        "mr": "पासवर्ड यशस्वीरीत्या बदलला गेला",
    },
    "Enter a valid 10-digit phone number": {
        "hi": "मान्य 10-अंकीय फोन नंबर दर्ज करें",
        "mr": "वैध १०-अंकी फोन नंबर प्रविष्ट करा",
    },
    "Password is incorrect": {
        "hi": "पासवर्ड गलत है",
        "mr": "पासवर्ड चुकीचा आहे",
    },
    "Phone number already in use by another account": {
        "hi": "यह फोन नंबर किसी अन्य खाते द्वारा उपयोग किया जा रहा है",
        "mr": "हा फोन नंबर दुसऱ्या खात्यात वापरला जात आहे",
    },
    "Phone number updated": {
        "hi": "फोन नंबर अपडेट हो गया",
        "mr": "फोन नंबर अपडेट केला गेला",
    },

    # Booking / Farmer / Operator / Customer / Delivery
    "Only farmers can create bookings": {
        "hi": "केवल किसान ही बुकिंग कर सकते हैं",
        "mr": "फक्त शेतकरीच बुकिंग करू शकतात",
    },
    "Invalid storage_id, quantity, duration, pickup_date or harvest age": {
        "hi": "अमान्य स्टोरेज आईडी, मात्रा, अवधि, पिकअप तिथि या कटाई आयु",
        "mr": "अवैध स्टोरेज आयडी, प्रमाण, कालावधी, पिकअप तारीख किंवा काढणी वय",
    },
    "Invalid harvest age": {
        "hi": "अमान्य कटाई आयु",
        "mr": "अवैध काढणी वय",
    },
    "Invalid risk level": {
        "hi": "अमान्य जोखिम स्तर",
        "mr": "अवैध जोखीम पातळी",
    },
    "Storage not available": {
        "hi": "कोल्ड स्टोरेज उपलब्ध नहीं है",
        "mr": "कोल्ड स्टोरेज उपलब्ध नाही",
    },
    "Insufficient capacity": {
        "hi": "स्टोरेज में पर्याप्त क्षमता उपलब्ध नहीं है",
        "mr": "स्टोरेजमध्ये पुरेशी क्षमता उपलब्ध नाही",
    },
    "Booking price out of range": {
        "hi": "बुकिंग राशि सीमा से बाहर है",
        "mr": "बुकिंग रक्कम मर्यादेबाहेर आहे",
    },
    "Booking created": {
        "hi": "बुकिंग सफलतापूर्वक बन गई",
        "mr": "बुकिंग यशस्वीरीत्या तयार झाली",
    },
    "Insufficient permissions": {
        "hi": "पर्याप्त अनुमति नहीं है",
        "mr": "पुरेशी परवानगी नाही",
    },
    "Only farmers can make payments": {
        "hi": "केवल किसान ही भुगतान कर सकते हैं",
        "mr": "फक्त शेतकरीच पेमेंट करू शकतात",
    },
    "Invalid method. Use: upi, card, netbanking, wallet": {
        "hi": "अमान्य भुगतान विधि। UPI, कार्ड, नेटबैंकिंग या वॉलेट चुनें",
        "mr": "अवैध पेमेंट पद्धत. UPI, कार्ड, नेटबँकिंग किंवा वॉलेट निवडा",
    },
    "Booking not found": {
        "hi": "बुकिंग नहीं मिली",
        "mr": "बुकिंग आढळली नाही",
    },
    "Already paid": {
        "hi": "इस बुकिंग का भुगतान पहले ही हो चुका है",
        "mr": "या बुकिंगचे पेमेंट आधीच झाले आहे",
    },
    "Booking can only be modified within 10 minutes of creation": {
        "hi": "बुकिंग केवल बनने के 10 मिनट के भीतर बदली जा सकती है",
        "mr": "बुकिंग तयार केल्यानंतर केवळ १० मिनिटांच्या आतच बदलता येते",
    },
    "Invalid booking quantity, duration or price": {
        "hi": "अमान्य बुकिंग मात्रा, अवधि या मूल्य",
        "mr": "अवैध बुकिंग प्रमाण, कालावधी किंवा किंमत",
    },
    "Booking modified": {
        "hi": "बुकिंग सफलतापूर्वक अपडेट हो गई",
        "mr": "बुकिंग यशस्वीरीत्या बदलली गेली",
    },
    "Not your booking": {
        "hi": "यह आपकी बुकिंग नहीं है",
        "mr": "ही तुमची बुकिंग नाही",
    },
    "Booking cancelled": {
        "hi": "बुकिंग रद्द कर दी गई",
        "mr": "बुकिंग रद्द केली गेली",
    },
    "Valid booking_id is required": {
        "hi": "मान्य बुकिंग आईडी आवश्यक है",
        "mr": "वैध बुकिंग आयडी आवश्यक आहे",
    },
    "Not your storage": {
        "hi": "यह आपका कोल्ड स्टोरेज नहीं है",
        "mr": "हे तुमचे कोल्ड स्टोरेज नाही",
    },
    "Invalid quantity or insufficient capacity": {
        "hi": "अमान्य मात्रा या अपर्याप्त स्टोरेज क्षमता",
        "mr": "अवैध प्रमाण किंवा अपुरी स्टोरेज क्षमता",
    },
    "Booking confirmed": {
        "hi": "बुकिंग स्वीकृत कर दी गई",
        "mr": "बुकिंग मंजूर झाली",
    },
    "Booking rejected": {
        "hi": "बुकिंग अस्वीकार कर दी गई",
        "mr": "बुकिंग नाकारली गेली",
    },
    "Operators only": {
        "hi": "केवल स्टोरेज ऑपरेटरों के लिए",
        "mr": "फक्त स्टोरेज ऑपरेटरसाठी",
    },
    "Valid delivery_boy_id is required": {
        "hi": "मान्य डिलीवरी पार्टनर आईडी आवश्यक है",
        "mr": "वैध डिलिव्हरी पार्टनर आयडी आवश्यक आहे",
    },
    "Order not found or not in your storage": {
        "hi": "ऑर्डर नहीं मिला या आपके स्टोरेज में नहीं है",
        "mr": "ऑर्डर आढळली नाही किंवा तुमच्या स्टोरेजमध्ये नाही",
    },
    "Delivery boy not found": {
        "hi": "डिलीवरी पार्टनर नहीं मिला",
        "mr": "डिलिव्हरी पार्टनर आढळला नाही",
    },
    "Valid storage_id required": {
        "hi": "मान्य स्टोरेज आईडी आवश्यक है",
        "mr": "वैध स्टोरेज आयडी आवश्यक आहे",
    },
    "Invalid storage status. Must be available, full, or maintenance": {
        "hi": "अमान्य स्टोरेज स्थिति। उपलब्ध, भरा हुआ या रखरखाव होना चाहिए",
        "mr": "अवैध स्टोरेज स्थिती. उपलब्ध, भरलेले किंवा देखभाल असणे आवश्यक आहे",
    },
    "Storage not found or not owned by you": {
        "hi": "स्टोरेज नहीं मिला या आपके स्वामित्व में नहीं है",
        "mr": "स्टोरेज आढळले नाही किंवा तुमच्या मालकीचे नाही",
    },
    "No updatable fields provided": {
        "hi": "अपडेट करने के लिए कोई फ़ील्ड नहीं दिया गया",
        "mr": "अपडेट करण्यासाठी कोणतेही फील्ड दिलेले नाही",
    },
    "Storage updated": {
        "hi": "स्टोरेज विवरण अपडेट हो गया",
        "mr": "स्टोरेज तपशील अपडेट झाला",
    },
    "Farmers only": {
        "hi": "केवल किसानों के लिए",
        "mr": "फक्त शेतकऱ्यांसाठी",
    },
    "lat, lon, and quantity_kg must be valid numbers": {
        "hi": "अक्षांश, देशांतर और मात्रा मान्य संख्याएं होनी चाहिए",
        "mr": "अक्षांश, रेखांश आणि प्रमाण वैध संख्या असाव्यात",
    },
    "Invalid coordinates or quantity_kg": {
        "hi": "अमान्य निर्देशांक या मात्रा",
        "mr": "अवैध निर्देशांक किंवा प्रमाण",
    },
    "Only farmers can create products": {
        "hi": "केवल किसान ही उत्पाद जोड़ सकते हैं",
        "mr": "फक्त शेतकरीच उत्पादने जोडू शकतात",
    },
    "Crop name is required.": {
        "hi": "फसल का नाम आवश्यक है।",
        "mr": "पिकाचे नाव आवश्यक आहे.",
    },
    "Price, quantity, and harvest age must be numbers.": {
        "hi": "मूल्य, मात्रा और कटाई आयु संख्या में होने चाहिए।",
        "mr": "किंमत, प्रमाण आणि काढणी वय संख्यांमध्ये असावेत.",
    },
    "Price must be greater than 0.": {
        "hi": "मूल्य 0 से अधिक होना चाहिए।",
        "mr": "किंमत ० पेक्षा जास्त असावी.",
    },
    "Quantity must be greater than 0.": {
        "hi": "मात्रा 0 से अधिक होनी चाहिए।",
        "mr": "प्रमाण ० पेक्षा जास्त असावे.",
    },
    "Harvest age cannot be negative.": {
        "hi": "कटाई आयु नकारात्मक नहीं हो सकती।",
        "mr": "काढणी वय ऋण असू शकत नाही.",
    },
    "Invalid risk_level.": {
        "hi": "अमान्य जोखिम स्तर।",
        "mr": "अवैध जोखीम पातळी.",
    },
    "Failed to create product. Please try again.": {
        "hi": "उत्पाद जोड़ने में विफल। कृपया पुनः प्रयास करें।",
        "mr": "उत्पादन तयार करण्यात अयशस्वी. कृपया पुन्हा प्रयत्न करा.",
    },
    "Not authorized.": {
        "hi": "अधिकृत नहीं हैं।",
        "mr": "अधिकृत नाही.",
    },
    "Product not found.": {
        "hi": "उत्पाद नहीं मिला।",
        "mr": "उत्पादन आढळले नाही.",
    },
    "Invalid numeric field.": {
        "hi": "अमान्य संख्यात्मक मान।",
        "mr": "अवैध संख्यात्मक फील्ड.",
    },
    "Available quantity cannot be negative.": {
        "hi": "उपलब्ध मात्रा नकारात्मक नहीं हो सकती।",
        "mr": "उपलब्ध प्रमाण ऋण असू शकत नाही.",
    },
    "Product not found": {
        "hi": "उत्पाद नहीं मिला",
        "mr": "उत्पादन आढळले नाही",
    },
    "Only customers can place orders": {
        "hi": "केवल ग्राहक ही ऑर्डर दे सकते हैं",
        "mr": "फक्त ग्राहकच ऑर्डर देऊ शकतात",
    },
    "Invalid product_id": {
        "hi": "अमान्य उत्पाद आईडी",
        "mr": "अवैध उत्पादन आयडी",
    },
    "Product not available": {
        "hi": "उत्पाद उपलब्ध नहीं है",
        "mr": "उत्पादन उपलब्ध नाही",
    },
    "product_id or storage_id is required": {
        "hi": "उत्पाद आईडी या स्टोरेज आईडी आवश्यक है",
        "mr": "उत्पादन आयडी किंवा स्टोरेज आयडी आवश्यक आहे",
    },
    "Invalid storage_id": {
        "hi": "अमान्य स्टोरेज आईडी",
        "mr": "अवैध स्टोरेज आयडी",
    },
    "quantity_kg and duration_days must be valid numbers": {
        "hi": "मात्रा और अवधि मान्य संख्याएं होनी चाहिए",
        "mr": "प्रमाण आणि कालावधी वैध संख्या असाव्यात",
    },
    "Invalid quantity_kg or duration_days": {
        "hi": "अमान्य मात्रा या अवधि",
        "mr": "अवैध प्रमाण किंवा कालावधी",
    },
    "Requested quantity exceeds available stock": {
        "hi": "मांगी गई मात्रा उपलब्ध स्टॉक से अधिक है",
        "mr": "मागितलेले प्रमाण उपलब्ध साठ्यापेक्षा जास्त आहे",
    },
    "Order placed successfully": {
        "hi": "ऑर्डर सफलतापूर्वक दे दिया गया",
        "mr": "ऑर्डर यशस्वीरीत्या दिली गेली",
    },
    "Only customers can view customer orders": {
        "hi": "केवल ग्राहक ही अपने ऑर्डर देख सकते हैं",
        "mr": "फक्त ग्राहकच ऑर्डर पाहू शकतात",
    },
    "Only customers can cancel orders": {
        "hi": "केवल ग्राहक ही ऑर्डर रद्द कर सकते हैं",
        "mr": "फक्त ग्राहकच ऑर्डर रद्द करू शकतात",
    },
    "Order not found": {
        "hi": "ऑर्डर नहीं मिला",
        "mr": "ऑर्डर आढळली नाही",
    },
    "Only pending orders can be cancelled": {
        "hi": "केवल लंबित ऑर्डर ही रद्द किए जा सकते हैं",
        "mr": "फक्त प्रलंबित ऑर्डरच रद्द करता येतात",
    },
    "Order cancelled": {
        "hi": "ऑर्डर रद्द कर दिया गया",
        "mr": "ऑर्डर रद्द केली गेली",
    },
    "Order confirmed": {
        "hi": "ऑर्डर स्वीकृत हो गया",
        "mr": "ऑर्डर मंजूर झाली",
    },
    "Order rejected, refund initiated": {
        "hi": "ऑर्डर अस्वीकृत, धनवापसी शुरू हो गई है",
        "mr": "ऑर्डर नाकारली, परतावा प्रक्रिया सुरू झाली",
    },
    "Marked as read": {
        "hi": "पठित के रूप में चिह्नित किया गया",
        "mr": "वाचलेले म्हणून चिन्हांकित केले",
    },
    "Delivery personnel only": {
        "hi": "केवल डिलीवरी कर्मियों के लिए",
        "mr": "फक्त डिलिव्हरी कर्मचाऱ्यांसाठी",
    },
    "Invalid status. Use: 'picked_up' or 'in_transit'": {
        "hi": "अमान्य स्थिति। 'picked_up' या 'in_transit' का उपयोग करें",
        "mr": "अवैध स्थिती. 'picked_up' किंवा 'in_transit' वापरा",
    },
    "Delivery not found or not assigned to you": {
        "hi": "डिलीवरी नहीं मिली या आपको आवंटित नहीं है",
        "mr": "डिलिव्हरी आढळली नाही किंवा तुम्हाला नेमलेली नाही",
    },
    "Delivery already completed": {
        "hi": "डिलीवरी पहले ही पूरी हो चुकी है",
        "mr": "डिलिव्हरी आधीच पूर्ण झाली आहे",
    },
    "Delivery completed successfully": {
        "hi": "डिलीवरी सफलतापूर्वक पूरी हुई",
        "mr": "डिलिव्हरी यशस्वीरीत्या पूर्ण झाली",
    },
    "Delivery not found": {
        "hi": "डिलीवरी नहीं मिली",
        "mr": "डिलिव्हरी आढळली नाही",
    },

    # Market, Weather, ML & AI Routes
    "cities param required": {
        "hi": "मंडी/शहर चुनना आवश्यक है",
        "mr": "बाजार/शहर निवडणे आवश्यक आहे",
    },
    "start and end must be valid YYYY-MM-DD dates": {
        "hi": "प्रारंभ और समाप्ति तिथियां मान्य YYYY-MM-DD प्रारूप में होनी चाहिए",
        "mr": "सुरुवात आणि शेवटच्या तारखा वैध YYYY-MM-DD स्वरूपात असाव्यात",
    },
    "days must be an integer": {
        "hi": "दिनों की संख्या एक पूर्णांक होनी चाहिए",
        "mr": "दिवसांची संख्या पूर्णांक असावी",
    },
    "city and commodity params are required": {
        "hi": "शहर और फसल दोनों चुनना आवश्यक है",
        "mr": "शहर आणि पीक दोन्ही निवडणे आवश्यक आहे",
    },
    "city param required": {
        "hi": "शहर चुनना आवश्यक है",
        "mr": "शहर निवडणे आवश्यक आहे",
    },
    "cities required": {
        "hi": "कम से कम एक मंडी चुनें",
        "mr": "किमान एक बाजार समिती निवडा",
    },
    "Sync already in progress.": {
        "hi": "डेटा सिंक पहले से चल रहा है।",
        "mr": "डेटा सिंक आधीच सुरू आहे.",
    },
    "Invalid forecast horizon": {
        "hi": "अमान्य पूर्वानुमान अवधि",
        "mr": "अवैध अंदाज कालावधी",
    },
    "city and commodity parameters are required": {
        "hi": "मंडी और फसल दोनों आवश्यक हैं",
        "mr": "बाजार आणि पीक दोन्ही आवश्यक आहेत",
    },
    "Internal server error while generating forecast": {
        "hi": "पूर्वानुमान तैयार करते समय सर्वर त्रुटि हुई",
        "mr": "अंदाज तयार करताना सर्व्हर त्रुटी आली",
    },
    "city and commodity are required": {
        "hi": "मंडी और फसल दोनों आवश्यक हैं",
        "mr": "बाजार आणि पीक दोन्ही आवश्यक आहेत",
    },
    "Insufficient data for trend analysis": {
        "hi": "रुझान विश्लेषण के लिए पर्याप्त ऐतिहासिक डेटा उपलब्ध नहीं है",
        "mr": "कल विश्लेषणासाठी पुरेसा ऐतिहासिक डेटा उपलब्ध नाही",
    },
    "Internal server error": {
        "hi": "आंतरिक सर्वर त्रुटि",
        "mr": "अंतर्गत सर्व्हर त्रुटी",
    },
    "Insufficient historical data for trend classification": {
        "hi": "रुझान वर्गीकरण के लिए पर्याप्त ऐतिहासिक डेटा उपलब्ध नहीं है",
        "mr": "कल वर्गीकरणासाठी पुरेसा ऐतिहासिक डेटा उपलब्ध नाही",
    },
    "Invalid numeric input for spoilage prediction.": {
        "hi": "फसल खराबी पूर्वानुमान के लिए अमान्य संख्यात्मक मान।",
        "mr": "पीक नासाडी अंदाजासाठी अवैध संख्यात्मक माहिती.",
    },
    "Spoilage model not trained yet.": {
        "hi": "खराबी पूर्वानुमान मॉडल अभी तैयार नहीं है।",
        "mr": "पीक नासाडी मॉडेल अद्याप तयार नाही.",
    },
    "Spoilage prediction failed.": {
        "hi": "खराबी पूर्वानुमान विफल रहा।",
        "mr": "पीक नासाडी अंदाज अयशस्वी झाला.",
    },
    "Price model unavailable.": {
        "hi": "मूल्य पूर्वानुमान मॉडल अभी उपलब्ध नहीं है।",
        "mr": "भाव अंदाज मॉडेल सध्या उपलब्ध नाही.",
    },
    "Invalid numeric input for price prediction.": {
        "hi": "मूल्य पूर्वानुमान के लिए अमान्य संख्यात्मक मान।",
        "mr": "भाव अंदाजासाठी अवैध संख्यात्मक माहिती.",
    },
    "Prediction failed.": {
        "hi": "पूर्वानुमान विफल रहा।",
        "mr": "अंदाज काढणे अयशस्वी झाले.",
    },
    "Classification model unavailable.": {
        "hi": "मूल्य वर्गीकरण मॉडल अभी उपलब्ध नहीं है।",
        "mr": "भाव वर्गीकरण मॉडेल सध्या उपलब्ध नाही.",
    },
    "Invalid numeric input for price classification.": {
        "hi": "मूल्य वर्गीकरण के लिए अमान्य संख्यात्मक मान।",
        "mr": "भाव वर्गीकरणासाठी अवैध संख्यात्मक माहिती.",
    },
    "Classification failed.": {
        "hi": "वर्गीकरण विफल रहा।",
        "mr": "वर्गीकरण अयशस्वी झाले.",
    },
    "Field 'commodity' is required.": {
        "hi": "फसल चुनना आवश्यक है।",
        "mr": "पीक निवडणे आवश्यक आहे.",
    },
    "Market model unavailable.": {
        "hi": "मंडी अनुशंसा मॉडल अभी उपलब्ध नहीं है।",
        "mr": "बाजार शिफारस मॉडेल सध्या उपलब्ध नाही.",
    },
    "Invalid numeric input for market recommendation.": {
        "hi": "मंडी अनुशंसा के लिए अमान्य संख्यात्मक मान।",
        "mr": "बाजार शिफारशीसाठी अवैध संख्यात्मक माहिती.",
    },
    "Recommendation failed.": {
        "hi": "अनुशंसा उत्पन्न करने में विफल।",
        "mr": "शिफारस तयार करण्यात अयशस्वी.",
    },
    "Both 'lat' and 'lon' parameters are required.": {
        "hi": "अक्षांश ('lat') और देशांतर ('lon') दोनों आवश्यक हैं।",
        "mr": "अक्षांश ('lat') आणि रेखांश ('lon') दोन्ही आवश्यक आहेत.",
    },
    "Latitude and longitude must be valid numerical values.": {
        "hi": "अक्षांश और देशांतर मान्य संख्याएं होनी चाहिए।",
        "mr": "अक्षांश आणि रेखांश वैध संख्या असाव्यात.",
    },
    "Coordinates out of bounds: lat [-90, 90], lon [-180, 180].": {
        "hi": "निर्देशांक सीमा से बाहर हैं: अक्षांश [-90, 90], देशांतर [-180, 180]।",
        "mr": "निर्देशांक मर्यादेबाहेर आहेत: अक्षांश [-90, 90], रेखांश [-180, 180].",
    },
    "Failed to fetch real-time weather from Open-Meteo provider.": {
        "hi": "Open-Meteo से लाइव मौसम डेटा प्राप्त करने में विफल।",
        "mr": "Open-Meteo कडून थेट हवामान डेटा मिळवण्यात अयशस्वी.",
    },
    "Failed to fetch current weather.": {
        "hi": "वर्तमान मौसम प्राप्त करने में विफल।",
        "mr": "सद्य हवामान मिळवण्यात अयशस्वी.",
    },
    "Failed to fetch weather forecast.": {
        "hi": "मौसम पूर्वानुमान प्राप्त करने में विफल।",
        "mr": "हवामान अंदाज मिळवण्यात अयशस्वी.",
    },
    "AI Advisor is temporarily unavailable. Please try again in a moment.": {
        "hi": "AI कृषि सलाहकार अस्थायी रूप से अनुपलब्ध है। कृपया थोड़ी देर बाद पुनः प्रयास करें।",
        "mr": "AI कृषी सल्लागार तात्पुरता अनुपलब्ध आहे. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.",
    },
    "Query message is required.": {
        "hi": "कृपया अपना प्रश्न लिखें।",
        "mr": "कृपया तुमचा प्रश्न लिहा.",
    },
    "AI Assistant is temporarily unavailable. Please try again in a moment.": {
        "hi": "AI सहायक अस्थायी रूप से अनुपलब्ध है। कृपया थोड़ी देर बाद पुनः प्रयास करें।",
        "mr": "AI सहाय्यक तात्पुरता अनुपलब्ध आहे. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.",
    },
    "AI Assistant is temporarily unavailable. Please try again later.": {
        "hi": "AI सहायक अस्थायी रूप से अनुपलब्ध है। कृपया बाद में पुनः प्रयास करें।",
        "mr": "AI सहाय्यक तात्पुरता अनुपलब्ध आहे. कृपया नंतर पुन्हा प्रयत्न करा.",
    },
    "Unable to retrieve current market data for this crop and location. Please try again.": {
        "hi": "इस फसल और मंडी के लिए वर्तमान बाजार डेटा प्राप्त नहीं हो सका। कृपया पुनः प्रयास करें।",
        "mr": "या पिकासाठी आणि बाजारासाठी सध्याचा बाजारभाव डेटा मिळू शकला नाही. कृपया पुन्हा प्रयत्न करा.",
    },
    "Gemini connection test failed. Please verify GEMINI_API_KEY and network access.": {
        "hi": "Gemini कनेक्शन परीक्षण विफल रहा। कृपया GEMINI_API_KEY और नेटवर्क जांचें।",
        "mr": "Gemini कनेक्शन चाचणी अयशस्वी झाली. कृपया GEMINI_API_KEY आणि नेटवर्क तपासा.",
    },
    "Not found": {
        "hi": "अनुरोधित संसाधन नहीं मिला",
        "mr": "विनंती केलेला डेटा सापडला नाही",
    },
}

_STATUS_WORDS = {
    "pending": {"hi": "लंबित", "mr": "प्रलंबित"},
    "confirmed": {"hi": "पुष्ट", "mr": "पुष्टी झालेली"},
    "paid": {"hi": "भुगतान पूर्ण", "mr": "पेमेंट पूर्ण"},
    "rejected": {"hi": "अस्वीकृत", "mr": "नाकारलेली"},
    "cancelled": {"hi": "रद्द", "mr": "रद्द केलेली"},
    "delivered": {"hi": "डिलीवर", "mr": "पोहोचवलेली"},
    "picked_up": {"hi": "उठा लिया गया", "mr": "उचललेली"},
    "in_transit": {"hi": "रास्ते में", "mr": "मार्गावर"},
}


def translate_text(text: Any, lang: str = "en") -> Any:
    """Translate a known English backend error or status message into 'hi' or 'mr'."""
    if not isinstance(text, str) or not text:
        return text
    lang = normalize_language(lang, "en")
    if lang == "en":
        return text

    exact = EXACT_TRANSLATIONS.get(text)
    if exact and lang in exact:
        return exact[lang]

    # Dynamic pattern matching
    m = re.match(r"^Please wait (\d+) seconds before requesting a new OTP$", text)
    if m:
        sec = m.group(1)
        if lang == "hi":
            return f"नया OTP अनुरोध करने से पहले कृपया {sec} सेकंड प्रतीक्षा करें"
        return f"नवीन OTP विनंती करण्यापूर्वी कृपया {sec} सेकंद प्रतीक्षा करा"

    m = re.match(r"^OTP verification failed:\s*(.+)$", text)
    if m:
        inner = translate_text(m.group(1).strip(), lang)
        if lang == "hi":
            return f"OTP सत्यापन विफल रहा: {inner}"
        return f"OTP सत्यापन अयशस्वी झाले: {inner}"

    m = re.match(r"^Missing required field:\s*(.+)$", text)
    if m:
        fld = m.group(1)
        if lang == "hi":
            return f"आवश्यक जानकारी अधूरी है: {fld}"
        return f"आवश्यक माहिती अपूर्ण आहे: {fld}"

    m = re.match(r"^Missing(?: required)? fields?:\s*(.+)$", text)
    if m:
        flds = m.group(1)
        if lang == "hi":
            return f"आवश्यक फ़ील्ड अधूरे हैं: {flds}"
        return f"आवश्यक फील्ड अपूर्ण आहेत: {flds}"

    m = re.match(r"^Missing:\s*(.+)$", text)
    if m:
        flds = m.group(1)
        if lang == "hi":
            return f"आवश्यक जानकारी अधूरी है: {flds}"
        return f"आवश्यक माहिती अपूर्ण आहे: {flds}"

    m = re.match(r"^Cannot pay for a '([^']+)' booking\. Must be confirmed first\.$", text)
    if m:
        st = _STATUS_WORDS.get(m.group(1), {}).get(lang, m.group(1))
        if lang == "hi":
            return f"'{st}' स्थिति वाली बुकिंग का भुगतान नहीं किया जा सकता। पहले पुष्टि होना आवश्यक है।"
        return f"'{st}' स्थितीतील बुकिंगचे पेमेंट करता येत नाही. आधी पुष्टी होणे आवश्यक आहे."

    m = re.match(r"^Cannot modify a '([^']+)' booking$", text)
    if m:
        st = _STATUS_WORDS.get(m.group(1), {}).get(lang, m.group(1))
        if lang == "hi":
            return f"'{st}' बुकिंग में बदलाव नहीं किया जा सकता"
        return f"'{st}' बुकिंगमध्ये बदल करता येत नाही"

    m = re.match(r"^Cannot cancel a '([^']+)' booking$", text)
    if m:
        st = _STATUS_WORDS.get(m.group(1), {}).get(lang, m.group(1))
        if lang == "hi":
            return f"'{st}' बुकिंग रद्द नहीं की जा सकती"
        return f"'{st}' बुकिंग रद्द करता येत नाही"

    m = re.match(r"^Already ([a-z_]+)$", text)
    if m:
        st = _STATUS_WORDS.get(m.group(1), {}).get(lang, m.group(1))
        if lang == "hi":
            return f"स्थिति पहले से '{st}' है"
        return f"स्थिती आधीच '{st}' आहे"

    m = re.match(r"^Order already ([a-z_]+)$", text)
    if m:
        st = _STATUS_WORDS.get(m.group(1), {}).get(lang, m.group(1))
        if lang == "hi":
            return f"ऑर्डर पहले से '{st}' है"
        return f"ऑर्डर आधीच '{st}' आहे"

    m = re.match(r"^Cannot assign delivery for '([^']+)' orders$", text)
    if m:
        st = _STATUS_WORDS.get(m.group(1), {}).get(lang, m.group(1))
        if lang == "hi":
            return f"'{st}' ऑर्डर के लिए डिलीवरी आवंटित नहीं की जा सकती"
        return f"'{st}' ऑर्डरसाठी डिलिव्हरी नियुक्त करता येत नाही"

    m = re.match(r"^Delivery assigned to (.+)$", text)
    if m:
        name = m.group(1)
        if lang == "hi":
            return f"{name} को डिलीवरी आवंटित की गई"
        return f"{name} यांना डिलिव्हरी नियुक्त केली आहे"

    m = re.match(r"^Status updated to ([a-z_]+)$", text)
    if m:
        st = _STATUS_WORDS.get(m.group(1), {}).get(lang, m.group(1))
        if lang == "hi":
            return f"स्थिति अपडेट की गई: {st}"
        return f"स्थिती अपडेट केली: {st}"

    m = re.match(r"^Payment of ₹([^\s]+) successful via (.+)$", text)
    if m:
        amt, method = m.group(1), m.group(2)
        if lang == "hi":
            return f"{method} द्वारा ₹{amt} का भुगतान सफल रहा"
        return f"{method} द्वारे ₹{amt} चे पेमेंट यशस्वी झाले"

    m = re.match(r"^'(.+)' added to market successfully\.$", text)
    if m:
        name = m.group(1)
        if lang == "hi":
            return f"'{name}' सफलतापूर्वक बाजार में जोड़ा गया।"
        return f"'{name}' यशस्वीरीत्या बाजारपेठेत जोडले गेले."

    m = re.match(r"^Invalid (.+)$", text)
    if m:
        fld = m.group(1)
        if lang == "hi":
            return f"अमान्य {fld}"
        return f"अवैध {fld}"

    m = re.match(r"^Could not generate XGBoost price forecast for (.+) in (.+)\.$", text)
    if m:
        comm, city = m.group(1), m.group(2)
        if lang == "hi":
            return f"{city} में {comm} के लिए XGBoost मूल्य पूर्वानुमान उत्पन्न नहीं हो सका।"
        return f"{city} मधील {comm} साठी XGBoost भाव अंदाज तयार करता आला नाही."

    m = re.match(r"^AI_SERVICE_UNAVAILABLE", text)
    if m:
        return EXACT_TRANSLATIONS["AI Assistant is temporarily unavailable. Please try again later."][lang]

    return text


def localize_json_payload(payload: Any, lang: str = "en") -> Any:
    """Safely translate user-facing error/message fields in an API response dict."""
    lang = normalize_language(lang, "en")
    if lang == "en" or not isinstance(payload, dict):
        return payload
    for field in ("error", "message"):
        if field in payload and isinstance(payload[field], str):
            payload[field] = translate_text(payload[field], lang)
    return payload
