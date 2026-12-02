"""
End-to-End Multilingual & Cross-Lingual RAG / AI Test Suite for FasalNet.

Verifies:
  - Language normalization and Flask request resolution (en, hi, mr)
  - Cross-lingual Hindi / Marathi RAG retrieval against ICAR agricultural chunks
  - Weather, XGBoost, Trend Indicator, Risk Engine, and Spoilage ML localization
  - Gemini AI Advisor prompt language rules, multi-turn language persistence/switching,
    numerical integrity, and strict no-fake-response error handling
  - Flask @app.after_request JSON localization across en/hi/mr
"""

import json
import os
import sys
import unittest
from unittest.mock import patch

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-for-fasalnet-i18n-12345")

from app import create_app
from ml.spoilage_predictor import predict_spoilage
from ml.trend_indicator_engine import calculate_trend_indicators
from rag.rag_service import retrieve_agricultural_context
from rag.vector_store import expand_multilingual_query, normalize_commodity_name
from services import ai_recommendation_service as ai_svc
from services.weather_service import (
    _build_fallback_weather,
    compute_agricultural_advisories,
    get_wmo_info,
)
from services.xgboost_forecast_service import generate_xgboost_weather_forecast
from utils.i18n import get_request_language, normalize_language
from utils.risk_engine import calculate_risk


def _has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in (text or ""))


class TestMultilingualSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

    def test_language_normalization_and_aliases(self):
        self.assertEqual(normalize_language("en"), "en")
        self.assertEqual(normalize_language("hi"), "hi")
        self.assertEqual(normalize_language("mr"), "mr")
        self.assertEqual(normalize_language("hi-IN"), "hi")
        self.assertEqual(normalize_language("mr-IN"), "mr")
        self.assertEqual(normalize_language("en-US"), "en")
        self.assertEqual(normalize_language("हिन्दी"), "hi")
        self.assertEqual(normalize_language("हिंदी"), "hi")
        self.assertEqual(normalize_language("मराठी"), "mr")
        self.assertEqual(normalize_language("मरा"), "mr")
        self.assertEqual(normalize_language("fr"), "en")
        self.assertEqual(normalize_language(None), "en")

    def test_request_language_resolution_priority(self):
        with self.app.test_request_context(
            "/api/ai/chat?language=hi",
            method="POST",
            headers={"X-Language": "en", "Accept-Language": "en-IN,en;q=0.9"},
            json={"language": "mr", "message": "hello"},
        ):
            self.assertEqual(get_request_language(), "mr")

        with self.app.test_request_context(
            "/api/ai/chat?lang=hi",
            method="GET",
            headers={"X-Language": "mr"},
        ):
            self.assertEqual(get_request_language(), "hi")

        with self.app.test_request_context(
            "/api/ai/chat",
            method="GET",
            headers={"X-Language": "mr-IN", "Accept-Language": "hi-IN"},
        ):
            self.assertEqual(get_request_language(), "mr")

        with self.app.test_request_context(
            "/api/ai/chat",
            method="GET",
            headers={"Accept-Language": "hi-IN,hi;q=0.9,en;q=0.8"},
        ):
            self.assertEqual(get_request_language(), "hi")

    def test_cross_lingual_rag_retrieval_for_hindi_and_marathi(self):
        self.assertEqual(normalize_commodity_name("कांदा"), "Onion")
        self.assertEqual(normalize_commodity_name("प्याज"), "Onion")
        self.assertEqual(normalize_commodity_name("टोमॅटो"), "Tomato")
        self.assertIn("Onion", expand_multilingual_query("कांदा साठवणूक बुरशी"))
        self.assertIn("Onion", expand_multilingual_query("प्याज भंडारण नमी"))

        rag_mr = retrieve_agricultural_context(
            crop="Onion",
            query="कांदा साठवणूक बुरशी नियंत्रण आणि बाजार विक्री",
            weather_risk="High",
            rain_expected_mm=18.0,
            top_k=3,
            language="mr",
        )
        self.assertEqual(rag_mr["language"], "mr")
        self.assertGreater(rag_mr["chunks_count"], 0)
        self.assertGreater(len(rag_mr["sources"]), 0)
        self.assertTrue(len(rag_mr["context_prompt_string"]) > 40)

        rag_hi = retrieve_agricultural_context(
            crop="Tomato",
            query="टमाटर भंडारण तापमान और रोग प्रबंधन",
            weather_risk="Low",
            rain_expected_mm=0.0,
            top_k=3,
            language="hi",
        )
        self.assertEqual(rag_hi["language"], "hi")
        self.assertGreater(rag_hi["chunks_count"], 0)
        self.assertGreater(len(rag_hi["sources"]), 0)

    def test_weather_localization_en_hi_mr(self):
        w_en = _build_fallback_weather(16.705, 74.243, days=7, language="en")
        w_hi = _build_fallback_weather(16.705, 74.243, days=7, language="hi")
        w_mr = _build_fallback_weather(16.705, 74.243, days=7, language="mr")

        self.assertEqual(w_en["language"], "en")
        self.assertEqual(w_hi["language"], "hi")
        self.assertEqual(w_mr["language"], "mr")

        self.assertTrue(_has_devanagari(w_hi["current"]["condition"]))
        self.assertTrue(_has_devanagari(w_mr["current"]["condition"]))
        self.assertNotEqual(w_hi["current"]["condition"], w_en["current"]["condition"])
        self.assertNotEqual(w_mr["current"]["condition"], w_en["current"]["condition"])
        self.assertTrue(_has_devanagari(w_hi["forecast"][0]["condition"]))
        self.assertTrue(_has_devanagari(w_mr["forecast"][0]["condition"]))

        # Heavy storm / clear WMO labels differ accurately between Hindi & Marathi
        storm_hi = get_wmo_info(95, "hi")
        storm_mr = get_wmo_info(95, "mr")
        self.assertTrue(_has_devanagari(storm_hi["label"]))
        self.assertTrue(_has_devanagari(storm_mr["label"]))
        self.assertNotEqual(storm_hi["label"], storm_mr["label"])

        # Day names and agricultural advisories localize cleanly
        self.assertTrue(_has_devanagari(w_hi["forecast"][0]["day_name"]))
        self.assertTrue(_has_devanagari(w_mr["forecast"][0]["day_name"]))

        adv_hi = compute_agricultural_advisories(
            {"wind_speed_10m": 24, "precipitation": 0, "relative_humidity_2m": 82, "temperature_2m": 31},
            {"precipitation_sum": [18.0, 2.0, 0.0], "temperature_2m_max": [31.0]},
            language="hi",
        )
        adv_mr = compute_agricultural_advisories(
            {"wind_speed_10m": 24, "precipitation": 0, "relative_humidity_2m": 82, "temperature_2m": 31},
            {"precipitation_sum": [18.0, 2.0, 0.0], "temperature_2m_max": [31.0]},
            language="mr",
        )
        self.assertTrue(all(_has_devanagari(a["title"]) and _has_devanagari(a["message"]) for a in adv_hi))
        self.assertTrue(all(_has_devanagari(a["title"]) and _has_devanagari(a["message"]) for a in adv_mr))
        self.assertNotEqual(adv_hi[0]["title"], adv_mr[0]["title"])

    def test_risk_spoilage_and_trend_localization_keeps_canonical_enums(self):
        # 1. Rule-based risk engine
        r_en = calculate_risk("Onion", 65, weather_temp_celsius=34, travel_delay_hours=6, language="en")
        r_hi = calculate_risk("Onion", 65, weather_temp_celsius=34, travel_delay_hours=6, language="hi")
        r_mr = calculate_risk("Onion", 65, weather_temp_celsius=34, travel_delay_hours=6, language="mr")

        self.assertEqual(r_en.risk_level, "CRITICAL")
        self.assertEqual(r_hi.risk_level, "CRITICAL")
        self.assertEqual(r_mr.risk_level, "CRITICAL")
        self.assertEqual(r_en.risk_score, r_hi.risk_score)
        self.assertEqual(r_en.risk_score, r_mr.risk_score)
        self.assertTrue(all(_has_devanagari(line) for line in r_hi.recommendations))
        self.assertTrue(all(_has_devanagari(line) for line in r_mr.recommendations))
        self.assertNotEqual(r_hi.recommendations[0], r_mr.recommendations[0])

        # 2. XGBoost spoilage ML predictor
        s_en = predict_spoilage("tomato", 32.0, 78.0, 60.0, 8.0, language="en")
        s_hi = predict_spoilage("tomato", 32.0, 78.0, 60.0, 8.0, language="hi")
        s_mr = predict_spoilage("tomato", 32.0, 78.0, 60.0, 8.0, language="mr")

        self.assertIn(s_en["risk_level"], ("SAFE", "RISKY", "CRITICAL"))
        self.assertEqual(s_en["risk_level"], s_hi["risk_level"])
        self.assertEqual(s_en["risk_level"], s_mr["risk_level"])
        self.assertEqual(s_en["risk_score"], s_hi["risk_score"])
        self.assertTrue(all(_has_devanagari(line) for line in s_hi["recommendations"]))
        self.assertTrue(all(_has_devanagari(line) for line in s_mr["recommendations"]))
        self.assertNotEqual(s_hi["recommendations"][0], s_mr["recommendations"][0])

        # 3. 30/60-day trend indicator engine
        series = [1800 + i * 12 for i in range(45)]
        t_en = calculate_trend_indicators(series, horizon_days=30, language="en")
        t_hi = calculate_trend_indicators(series, horizon_days=30, language="hi")
        t_mr = calculate_trend_indicators(series, horizon_days=30, language="mr")

        self.assertEqual(t_en["direction"], t_hi["direction"])
        self.assertEqual(t_en["direction"], t_mr["direction"])
        self.assertTrue(_has_devanagari(t_hi["reason"]))
        self.assertTrue(_has_devanagari(t_mr["reason"]))
        self.assertNotEqual(t_hi["reason"], t_mr["reason"])

    @patch("services.xgboost_forecast_service.fetch_market_prices", return_value=([], None))
    def test_xgboost_insufficient_data_error_localized(self, _mock_prices):
        res_hi = generate_xgboost_weather_forecast("Pune", "Onion", horizon_days=7, language="hi")
        res_mr = generate_xgboost_weather_forecast("Pune", "Onion", horizon_days=7, language="mr")
        self.assertEqual(res_hi["status"], "error")
        self.assertEqual(res_mr["status"], "error")
        self.assertTrue(_has_devanagari(res_hi["error"]))
        self.assertTrue(_has_devanagari(res_mr["error"]))
        self.assertNotEqual(res_hi["error"], res_mr["error"])

    def _fake_context(self, language="en", city="Sangli", commodity="Onion", days=7):
        return {
            "status": "ok",
            "language": language,
            "city": city,
            "commodity": commodity,
            "recommendation": "Hold in ventilated storage",
            "reason": "Forecast up 6.4%",
            "market_analysis": f"{city} APMC modal price ₹2400/qtl; Kolhapur APMC ₹2550/qtl",
            "price_forecast_summary": f"₹2400 -> ₹2555 ({days}d)",
            "weather_impact": "29°C, 68% RH",
            "crop_advice": "ICAR-DOGR: Store cured onions at 65-70% RH.",
            "risk_level": "Low",
            "confidence": "High",
            "suggested_action": "Cure bulbs before storage",
            "market_context": {
                "current_price": 2400.0,
                "target_price": 2555.0,
                "direction": "UP",
                "forecast_pct_change": 6.46,
                "temperature_c": 29.0,
                "humidity_percent": 68,
                "rainfall_sum_mm": 4.2,
                "rainy_days": 1,
                "weather_risk": "Low",
                "confidence": "High",
                "data_points": 90,
            },
            "weather": {
                "rainfall_sum_mm": 4.2,
                "weather_risk": "Low",
            },
            "sources": [{"source": "ICAR-DOGR", "title": "Onion Curing"}],
            "nearby_markets": [],
        }

    def test_gemini_advisor_and_multiturn_language_switching(self):
        captured_calls = []

        def fake_gemini(prompt, system_instruction="", max_tokens=1500, json_mode=False):
            captured_calls.append({"prompt": prompt, "system": system_instruction, "json_mode": json_mode})
            if json_mode:
                return (
                    json.dumps({
                        "recommendation": "कांदा चाळीत साठवा (₹2,400 ते ₹2,555/क्विंटल)",
                        "reason": "पुढील ७ दिवसांत भाव +6.46% वाढण्याची शक्यता आहे.",
                        "market_analysis": "Sangli APMC ₹2,400/क्विंटल, Kolhapur APMC ₹2,555/क्विंटल.",
                        "price_forecast_summary": "₹2,400 वरून ₹2,555/क्विंटल अपेक्षित.",
                        "weather_impact": "पाऊस 4.2 मिमी असल्याने वातावरण अनुकूल आहे.",
                        "crop_advice": "ICAR-DOGR नुसार 65-70% आर्द्रतेत साठवणूक करा.",
                        "risk_level": "Low",
                        "confidence": "High",
                        "suggested_action": "कांद्याची योग्य क्युरिंग करून साठवणूक करा.",
                    }, ensure_ascii=False),
                    "gemini-2.5-flash",
                    None,
                )
            if "MARATHI" in system_instruction:
                return (
                    "Sangli APMC मध्ये कांद्याचा भाव ₹2,400/क्विंटल असून पुढील ७ दिवसांत ₹2,555/क्विंटल पर्यंत जाण्याची शक्यता आहे (ICAR-DOGR).",
                    "gemini-2.5-flash",
                    None,
                )
            return (
                "Sangli APMC में प्याज का भाव ₹2,400/क्विंटल है और अगले 14 दिनों में ₹2,555/क्विंटल तक जाने का अनुमान है (ICAR-DOGR)।",
                "gemini-2.5-flash",
                None,
            )

        ai_svc._advice_cache.clear()
        with patch("services.ai_recommendation_service.build_ai_context") as mock_ctx, patch(
            "services.ai_recommendation_service.call_gemini_llm", side_effect=fake_gemini
        ):
            mock_ctx.side_effect = lambda **kw: self._fake_context(
                language=kw.get("language", "en"),
                city=kw.get("city", "Sangli"),
                commodity=kw.get("commodity", "Onion"),
                days=kw.get("days", 7),
            )

            # Turn 0: Structured Marathi advisory
            advice_mr = ai_svc.get_agricultural_market_advice("Sangli", "Onion", days=7, language="mr")
            self.assertEqual(advice_mr["language"], "mr")
            self.assertEqual(advice_mr["risk_level"], "Low")
            self.assertEqual(advice_mr["confidence"], "High")
            self.assertTrue(_has_devanagari(advice_mr["recommendation"]))
            self.assertIn("2,400", advice_mr["recommendation"])
            self.assertIn("MARATHI", captured_calls[-1]["system"])

            # Turn 1: Chat in Marathi
            chat_mr = ai_svc.ask_ai_farmer_chat(
                message="कांदा विक्री करावी का?",
                city="Sangli",
                commodity="Onion",
                days=7,
                conversation_id="conv-i18n-1",
                language="mr",
            )
            self.assertTrue(chat_mr["success"])
            self.assertEqual(chat_mr["language"], "mr")
            self.assertTrue(_has_devanagari(chat_mr["reply"]))
            self.assertIn("2,400", chat_mr["reply"])

            # Turn 2: Follow-up switches to Hindi while preserving session context
            chat_hi = ai_svc.ask_ai_farmer_chat(
                message="14 दिन बाद क्या स्थिति रहेगी?",
                city="Sangli",
                commodity="Onion",
                days=7,
                conversation_id="conv-i18n-1",
                language="hi",
            )
            self.assertTrue(chat_hi["success"])
            self.assertEqual(chat_hi["language"], "hi")
            self.assertIn("HINDI", captured_calls[-1]["system"])
            self.assertIn("previous", captured_calls[-1]["system"].lower().replace("another", "previous"))
            self.assertIn("2,400", chat_hi["reply"])

        # Strict failure test: never return fake/static chat response if Gemini fails
        with patch("services.ai_recommendation_service.build_ai_context") as mock_ctx, patch(
            "services.ai_recommendation_service.call_gemini_llm", return_value=(None, None, "GEMINI_API_KEY missing")
        ):
            mock_ctx.return_value = self._fake_context(language="hi")
            fail_hi = ai_svc.ask_ai_farmer_chat(
                message="प्याज कब बेचें?",
                city="Sangli",
                commodity="Onion",
                conversation_id="conv-fail-1",
                language="hi",
            )
            self.assertFalse(fail_hi["success"])
            self.assertEqual(fail_hi["error_code"], "AI_SERVICE_UNAVAILABLE")
            self.assertTrue(_has_devanagari(fail_hi["error"]))

    def test_flask_after_request_localizes_route_errors(self):
        resp_hi = self.client.post(
            "/api/ai/chat",
            json={"message": ""},
            headers={"X-Language": "hi"},
        )
        self.assertEqual(resp_hi.status_code, 400)
        data_hi = resp_hi.get_json()
        self.assertTrue(_has_devanagari(data_hi["message"]))
        self.assertTrue(_has_devanagari(data_hi["error"]))

        resp_mr = self.client.post(
            "/api/ai/chat",
            json={"message": ""},
            headers={"X-Language": "mr"},
        )
        self.assertEqual(resp_mr.status_code, 400)
        data_mr = resp_mr.get_json()
        self.assertTrue(_has_devanagari(data_mr["message"]))
        self.assertTrue(_has_devanagari(data_mr["error"]))
        self.assertNotEqual(data_hi["message"], data_mr["message"])

        login_mr = self.client.post(
            "/api/auth/login",
            json={},
            headers={"X-Language": "mr"},
        )
        self.assertEqual(login_mr.status_code, 400)
        login_data = login_mr.get_json()
        self.assertTrue(_has_devanagari(login_data.get("error", "")))

    def test_cors_always_allows_vercel_production_and_previews(self):
        with patch.dict(os.environ, {"CORS_ORIGINS": "http://localhost:3000"}):
            prod_app = create_app()
            prod_client = prod_app.test_client()
            for origin in ("https://fasal-net.vercel.app", "https://fasal-net-preview-123.vercel.app"):
                resp = prod_client.options(
                    "/api/auth/login",
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "content-type,x-language,accept-language",
                    },
                )
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), origin)
                self.assertIn("x-language", resp.headers.get("Access-Control-Allow-Headers", "").lower())


if __name__ == "__main__":
    unittest.main()
