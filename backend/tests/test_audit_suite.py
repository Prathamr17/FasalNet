"""
Comprehensive End-to-End Backend Audit Test Suite for FasalNet.

Uses an isolated in-memory database fake so tests never modify or delete real
production/development database records, while exercising the real Flask app,
blueprints, password hashing, JWT generation/validation, role enforcement,
phone/email normalization, Google OAuth verification, OTP signup/reset, and
input validation across backend modules.
"""

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-for-fasalnet-audit-12345")
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")

from werkzeug.security import generate_password_hash
from app import create_app
from utils.auth_helpers import (
    is_valid_10_digit_phone,
    normalize_email,
    normalize_phone,
    safe_check_password,
)


class InMemoryDB:
    """Controlled in-memory store simulating PostgreSQL queries for auth & route tests."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.next_user_id = 100
        self.users = [
            {
                "id": 1,
                "name": "Ramesh Jadhav",
                "phone": "9000000001",
                "email": "ramesh@demo.com",
                "password_hash": generate_password_hash("farmer123"),
                "role": "farmer",
                "district": "Kolhapur",
                "state": "Maharashtra",
                "language": "en",
                "created_at": datetime(2026, 4, 18, 6, 32, tzinfo=timezone.utc),
            },
            {
                "id": 2,
                "name": "Sunita Patil",
                "phone": "9000000002",
                "email": "sunita@demo.com",
                "password_hash": generate_password_hash("operator123"),
                "role": "operator",
                "district": "Kolhapur",
                "state": "Maharashtra",
                "language": "en",
                "created_at": datetime(2026, 4, 18, 6, 32, tzinfo=timezone.utc),
            },
            {
                "id": 3,
                "name": "Arjun Mehta",
                "phone": "9000000003",
                "email": "arjun@demo.com",
                "password_hash": generate_password_hash("customer123"),
                "role": "customer",
                "district": "Pune",
                "state": "Maharashtra",
                "language": "en",
                "created_at": datetime(2026, 4, 18, 6, 32, tzinfo=timezone.utc),
            },
        ]
        self.otp_codes = []
        self.storages = [
            {
                "id": 10,
                "operator_id": 2,
                "name": "Test Cold Hub",
                "status": "available",
                "total_capacity_kg": Decimal("10000.00"),
                "available_capacity_kg": Decimal("5000.00"),
                "price_per_kg_per_day": Decimal("2.00"),
                "lat": Decimal("16.705"),
                "lon": Decimal("74.243"),
                "district": "Kolhapur",
                "state": "Maharashtra",
                "address": "Test Road",
            }
        ]
        self.products = [
            {
                "id": 5,
                "farmer_id": 1,
                "storage_id": 10,
                "name": "Onion",
                "category": "vegetables",
                "description": "Fresh Nashik/Kolhapur onion",
                "price_per_kg": Decimal("25.00"),
                "quantity_kg": Decimal("500.00"),
                "available_kg": Decimal("500.00"),
                "harvest_age_days": 3,
                "risk_level": "SAFE",
                "is_active": True,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        ]
        self.bookings = []

    def query(self, sql, params=None, fetchone=False, fetchall=False, commit=False):
        params = params or ()
        s = " ".join(sql.strip().split())
        sl = s.lower()

        # information_schema check
        if "information_schema.columns" in sl:
            return {"1": 1}

        # USERS queries
        if sl.startswith("select id from users where phone = %s and id!=%s") or "where phone=%s and id!=%s" in sl:
            ph, uid = params
            for u in self.users:
                if u["phone"] == ph and str(u["id"]) != str(uid):
                    return {"id": u["id"]}
            return None

        if sl.startswith("select id from users where phone"):
            ph = params[0]
            for u in self.users:
                if u["phone"] == ph:
                    return {"id": u["id"]}
            return None

        if "from users where lower(email)=lower(%s) and id!=%s" in sl or "from users where lower(email) = lower(%s) and id!=%s" in sl:
            em, uid = params
            for u in self.users:
                if (u.get("email") or "").lower() == (em or "").lower() and str(u["id"]) != str(uid):
                    return {"id": u["id"]}
            return None

        if sl.startswith("select id from users where lower(email)"):
            em = (params[0] or "").lower()
            for u in self.users:
                if (u.get("email") or "").lower() == em:
                    return {"id": u["id"]}
            return None

        if sl.startswith("select * from users where phone = %s or phone = %s"):
            p1, p2 = params
            for u in self.users:
                if u["phone"] in (p1, p2):
                    return dict(u)
            return None

        if sl.startswith("select * from users where lower(email)=lower(%s)"):
            em = (params[0] or "").lower()
            for u in self.users:
                if (u.get("email") or "").lower() == em:
                    return dict(u)
            return None

        if sl.startswith("select password_hash from users where id=%s"):
            uid = int(params[0])
            for u in self.users:
                if u["id"] == uid:
                    return {"password_hash": u["password_hash"]}
            return None

        if "from users where id" in sl and sl.startswith("select"):
            uid = int(params[0])
            for u in self.users:
                if u["id"] == uid:
                    return {k: v for k, v in u.items() if k != "password_hash"}
            return None

        if sl.startswith("insert into users (name, phone, email, password_hash, role, district, state, language)"):
            name, phone, email, pw_hash, role, district, state, lang = params
            self.next_user_id += 1
            row = {
                "id": self.next_user_id,
                "name": name,
                "phone": phone,
                "email": email,
                "password_hash": pw_hash,
                "role": role,
                "district": district,
                "state": state,
                "language": lang,
                "created_at": datetime.now(timezone.utc),
            }
            self.users.append(row)
            return {k: v for k, v in row.items() if k != "password_hash"}

        if sl.startswith("insert into users (name, phone, email, password_hash, role, language, district, state)"):
            name, phone, email, pw_hash, role, lang, district, state = params
            self.next_user_id += 1
            row = {
                "id": self.next_user_id,
                "name": name,
                "phone": phone,
                "email": email,
                "password_hash": pw_hash,
                "role": role,
                "district": district,
                "state": state,
                "language": lang,
                "created_at": datetime.now(timezone.utc),
            }
            self.users.append(row)
            return {k: v for k, v in row.items() if k != "password_hash"}

        if sl.startswith("insert into users (name, phone, email, password_hash, role, language)"):
            name, phone, email, pw_hash, role = params[:5]
            lang = params[5] if len(params) > 5 else "en"
            self.next_user_id += 1
            row = {
                "id": self.next_user_id,
                "name": name,
                "phone": phone,
                "email": email,
                "password_hash": pw_hash,
                "role": role,
                "district": None,
                "state": None,
                "language": lang,
                "created_at": datetime.now(timezone.utc),
            }
            self.users.append(row)
            return {k: v for k, v in row.items() if k != "password_hash"}

        if sl.startswith("update users set password_hash=%s"):
            pw_hash, uid = params
            for u in self.users:
                if u["id"] == int(uid):
                    u["password_hash"] = pw_hash
            return None

        if sl.startswith("update users set phone=%s"):
            ph, uid = params
            for u in self.users:
                if u["id"] == int(uid):
                    u["phone"] = ph
            return None

        if sl.startswith("update users set "):
            # Generic profile update
            uid = int(params[-1])
            target = next((u for u in self.users if u["id"] == uid), None)
            if not target:
                return None
            set_part = s.split("SET ", 1)[1].split(" WHERE ")[0]
            assigns = [a.strip() for a in set_part.split(",")]
            p_idx = 0
            for a in assigns:
                col = a.split("=")[0].strip()
                if "%s" in a:
                    target[col] = params[p_idx]
                    p_idx += 1
            return {k: v for k, v in target.items() if k != "password_hash"}

        # OTP_CODES queries
        if sl.startswith("insert into otp_codes"):
            oid, email, otp_hash, purpose, expires_at, created_at = params
            rec = {
                "id": oid,
                "email": email,
                "otp_hash": otp_hash,
                "purpose": purpose,
                "expires_at": expires_at,
                "attempt_count": 0,
                "is_verified": False,
                "created_at": created_at,
            }
            self.otp_codes.append(rec)
            return dict(rec)

        if "from otp_codes" in sl and "order by created_at desc limit 1" in sl:
            em, purpose = params
            matches = [
                r for r in self.otp_codes
                if r["email"].lower() == em.lower() and r["purpose"] == purpose and not r["is_verified"]
            ]
            return dict(matches[-1]) if matches else None

        if sl.startswith("update otp_codes set attempt_count"):
            oid = params[0]
            for r in self.otp_codes:
                if r["id"] == oid:
                    r["attempt_count"] += 1
            return None

        if sl.startswith("update otp_codes set is_verified=true"):
            oid = params[0]
            for r in self.otp_codes:
                if r["id"] == oid:
                    r["is_verified"] = True
            return None

        # STORAGES queries
        if "from storages" in sl and "where 1=1" in sl:
            return [dict(st) for st in self.storages]

        if "select total_capacity_kg from storages where id=%s and operator_id=%s" in sl:
            sid, op_id = params
            for st in self.storages:
                if st["id"] == int(sid) and st["operator_id"] == int(op_id):
                    return {"total_capacity_kg": st["total_capacity_kg"]}
            return None

        # PRODUCTS queries
        if "from products p" in sl and "where p.is_active = true" in sl:
            res = []
            for p in self.products:
                if p["is_active"] and p["available_kg"] > 0:
                    row = dict(p)
                    row["image_emoji"] = "🌾"
                    row["storage_name"] = "Test Cold Hub"
                    row["district"] = "Kolhapur"
                    row["state"] = "Maharashtra"
                    row["storage_address"] = "Test Road"
                    row["farmer_name"] = "Ramesh Jadhav"
                    row["farmer_phone"] = "9000000001"
                    res.append(row)
            return res

        if "select farmer_id from products where id = %s" in sl:
            pid = int(params[0])
            for p in self.products:
                if p["id"] == pid:
                    return {"farmer_id": p["farmer_id"]}
            return None

        # PAYMENTS / NOTIFICATIONS / MISC
        if sl.startswith("insert into notifications"):
            return None
        if "from payments p" in sl:
            return []

        return [] if fetchall else None


class TestFasalNetAuditSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = cls.app.test_client()

    def setUp(self):
        self.db = InMemoryDB()
        self.patchers = [
            patch("routes.auth.query", side_effect=self.db.query),
            patch("routes.otp.query", side_effect=self.db.query),
            patch("routes.settings.query", side_effect=self.db.query),
            patch("routes.farmer.query", side_effect=self.db.query),
            patch("routes.customer.query", side_effect=self.db.query),
            patch("routes.booking.query", side_effect=self.db.query),
            patch("routes.operator.query", side_effect=self.db.query),
            patch("models.otp_model.query", side_effect=self.db.query),
            patch("helpers.password_reset_helper.query", side_effect=self.db.query),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()

    # 1. Normalization & password safety helpers
    def test_phone_and_email_normalization_and_password_safety(self):
        self.assertEqual(normalize_phone(" 9000000001 "), "9000000001")
        self.assertEqual(normalize_phone("+91 90000-00001"), "9000000001")
        self.assertEqual(normalize_phone("919000000001"), "9000000001")
        self.assertEqual(normalize_phone("09000000001"), "9000000001")
        self.assertTrue(is_valid_10_digit_phone("9000000001"))
        self.assertFalse(is_valid_10_digit_phone("12345"))
        self.assertEqual(normalize_email("  User@Example.COM "), "user@example.com")
        self.assertFalse(safe_check_password(None, "farmer123"))
        self.assertFalse(safe_check_password("not-a-valid-hash", "farmer123"))

    # 2. Health check
    def test_health_endpoint(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("modules", data)

    # 3. Demo Farmer & Operator login + role verification
    def test_demo_farmer_and_operator_login(self):
        r1 = self.client.post("/api/auth/login", json={"phone": "9000000001", "password": "farmer123"})
        self.assertEqual(r1.status_code, 200)
        d1 = r1.get_json()
        self.assertIn("token", d1)
        self.assertEqual(d1["user"]["role"], "farmer")
        self.assertNotIn("password_hash", d1["user"])

        # Login with +91 country code & spacing should normalize cleanly
        r1_fmt = self.client.post("/api/auth/login", json={"phone": "+91 90000 00001", "password": "farmer123"})
        self.assertEqual(r1_fmt.status_code, 200)

        r2 = self.client.post("/api/auth/login", json={"phone": "9000000002", "password": "operator123"})
        self.assertEqual(r2.status_code, 200)
        d2 = r2.get_json()
        self.assertIn("token", d2)
        self.assertEqual(d2["user"]["role"], "operator")

    # 4. Invalid login produces safe uniform 401 without user enumeration
    def test_invalid_login_uniform_error(self):
        r_wrong_pw = self.client.post("/api/auth/login", json={"phone": "9000000001", "password": "wrong"})
        r_unknown = self.client.post("/api/auth/login", json={"phone": "9999999999", "password": "wrong"})
        self.assertEqual(r_wrong_pw.status_code, 401)
        self.assertEqual(r_unknown.status_code, 401)
        self.assertEqual(r_wrong_pw.get_json()["error"], r_unknown.get_json()["error"])

    # 5. Registration -> Login -> /api/auth/me lifecycle + role restriction
    def test_signup_then_login_and_role_restriction(self):
        # Admin signup must be blocked
        r_admin = self.client.post("/api/auth/signup", json={
            "name": "Bad Admin", "phone": "9888888888", "password": "password123", "role": "admin"
        })
        self.assertEqual(r_admin.status_code, 400)

        # Valid farmer signup with +91 formatting & uppercase email
        r_signup = self.client.post("/api/auth/signup", json={
            "name": "Test Farmer",
            "phone": "+91 98765-43210",
            "email": "TestFarmer@Example.COM",
            "password": "password123",
            "role": "farmer",
            "district": "Pune",
        })
        self.assertEqual(r_signup.status_code, 201)
        s_data = r_signup.get_json()
        self.assertEqual(s_data["user"]["phone"], "9876543210")
        self.assertEqual(s_data["user"]["email"], "testfarmer@example.com")

        # Duplicate phone blocked
        r_dup = self.client.post("/api/auth/signup", json={
            "name": "Dup", "phone": "9876543210", "password": "password123", "role": "farmer"
        })
        self.assertEqual(r_dup.status_code, 409)

        # Login with newly registered account
        r_login = self.client.post("/api/auth/login", json={"phone": "9876543210", "password": "password123"})
        self.assertEqual(r_login.status_code, 200)
        tok = r_login.get_json()["token"]

        # Verify /api/auth/me with JWT
        r_me = self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
        self.assertEqual(r_me.status_code, 200)
        self.assertEqual(r_me.get_json()["user"]["phone"], "9876543210")

    # 6. JWT validation & protected routes + RBAC
    def test_jwt_validation_and_rbac(self):
        # Missing token
        r_no_tok = self.client.get("/api/auth/me")
        self.assertEqual(r_no_tok.status_code, 401)
        self.assertIn("error", r_no_tok.get_json())

        # Invalid token
        r_bad_tok = self.client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
        self.assertEqual(r_bad_tok.status_code, 401)
        self.assertIn("error", r_bad_tok.get_json())

        # Farmer cannot access operator dashboard
        farmer_tok = self.client.post("/api/auth/login", json={"phone": "9000000001", "password": "farmer123"}).get_json()["token"]
        r_op_dash = self.client.get("/api/operator/dashboard", headers={"Authorization": f"Bearer {farmer_tok}"})
        self.assertEqual(r_op_dash.status_code, 403)

        # Customer cannot access /api/bookings or create farmer products
        cust_tok = self.client.post("/api/auth/login", json={"phone": "9000000003", "password": "customer123"}).get_json()["token"]
        self.assertEqual(self.client.get("/api/bookings", headers={"Authorization": f"Bearer {cust_tok}"}).status_code, 403)
        self.assertEqual(self.client.post("/api/farmer/products", json={"name": "Onion", "price_per_kg": 10, "quantity_kg": 10}, headers={"Authorization": f"Bearer {cust_tok}"}).status_code, 403)

    # 7. Google OAuth verification (mocked tokeninfo)
    def test_google_oauth_verification(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "aud": os.environ["GOOGLE_CLIENT_ID"],
            "email_verified": "true",
            "email": "GoogleFarmer@Example.com",
            "name": "Google Farmer",
        }
        with patch("routes.auth.http_requests.get", return_value=mock_resp):
            r = self.client.post("/api/auth/google", json={"id_token": "fake-id-token", "role": "farmer"})
            self.assertEqual(r.status_code, 200)
            data = r.get_json()
            self.assertIn("token", data)
            self.assertEqual(data["user"]["email"], "googlefarmer@example.com")
            self.assertRegex(data["user"]["phone"], r"^\d{10}$")

        # Admin escalation via Google OAuth must be blocked
        r_admin = self.client.post("/api/auth/google", json={"id_token": "fake-id-token", "role": "admin"})
        self.assertEqual(r_admin.status_code, 400)

    # 8. OTP signup & password reset lifecycle
    def test_otp_signup_and_password_reset(self):
        with patch("services.email_service.EmailService.send_otp_email", return_value=True), \
             patch("services.email_service.EmailService.send_notification_email", return_value=True), \
             patch("utils.otp_utils.OTPUtils.generate_otp", return_value="654321"):

            r_send = self.client.post("/api/otp/send", json={"email": "NewUser@Test.com", "purpose": "SIGNUP"})
            self.assertEqual(r_send.status_code, 200)

            r_signup = self.client.post("/api/otp/signup-with-otp", json={
                "name": "OTP Farmer",
                "phone": "+91 9777766666",
                "email": "newuser@test.com",
                "password": "otpPass123",
                "otp": "654321",
                "role": "farmer",
            })
            self.assertEqual(r_signup.status_code, 201)
            self.assertEqual(r_signup.get_json()["user"]["phone"], "9777766666")

            # Password reset flow (case-insensitive email)
            r_fp_send = self.client.post("/api/otp/send", json={"email": "NEWUSER@TEST.COM", "purpose": "FORGOT_PASSWORD"})
            self.assertEqual(r_fp_send.status_code, 200)

            r_reset = self.client.post("/api/otp/reset-password", json={
                "email": "NewUser@Test.COM",
                "otp": "654321",
                "new_password": "newOtpPass456",
            })
            self.assertEqual(r_reset.status_code, 200)

            # Old password rejected, new password succeeds
            self.assertEqual(self.client.post("/api/auth/login", json={"phone": "9777766666", "password": "otpPass123"}).status_code, 401)
            self.assertEqual(self.client.post("/api/auth/login", json={"phone": "9777766666", "password": "newOtpPass456"}).status_code, 200)

    # 9. Customer products & input validation audit fixes
    def test_products_and_route_input_validation(self):
        r_prod = self.client.get("/api/products")
        self.assertEqual(r_prod.status_code, 200)
        self.assertEqual(r_prod.get_json()["count"], 1)

        farmer_tok = self.client.post("/api/auth/login", json={"phone": "9000000001", "password": "farmer123"}).get_json()["token"]
        op_tok = self.client.post("/api/auth/login", json={"phone": "9000000002", "password": "operator123"}).get_json()["token"]
        cust_tok = self.client.post("/api/auth/login", json={"phone": "9000000003", "password": "customer123"}).get_json()["token"]

        # Negative / zero recommendation quantity must return 400 (not ZeroDivisionError)
        r_rec = self.client.post("/api/storages/recommend", json={"lat": 16.7, "lon": 74.2, "quantity_kg": 0}, headers={"Authorization": f"Bearer {farmer_tok}"})
        self.assertEqual(r_rec.status_code, 400)

        # Updating non-existent product returns 404 (not 403)
        r_up = self.client.put("/api/farmer/products/9999", json={"name": "Tomato"}, headers={"Authorization": f"Bearer {farmer_tok}"})
        self.assertEqual(r_up.status_code, 404)

        # Negative order quantity blocked with 400
        r_ord = self.client.post("/api/orders", json={"storage_id": 10, "product_name": "Onion", "quantity_kg": -5, "delivery_date": "2026-12-10"}, headers={"Authorization": f"Bearer {cust_tok}"})
        self.assertEqual(r_ord.status_code, 400)

        # Invalid storage status blocked with 400
        r_st = self.client.put("/api/storage/update", json={"storage_id": 10, "status": "bogus"}, headers={"Authorization": f"Bearer {op_tok}"})
        self.assertEqual(r_st.status_code, 400)

        # Invalid booking_id on approve returns 400 (not 500)
        r_app = self.client.post("/api/approve", json={"booking_id": "abc"}, headers={"Authorization": f"Bearer {op_tok}"})
        self.assertEqual(r_app.status_code, 400)

        # Invalid market dates & xgboost POST days return 400
        self.assertEqual(self.client.get("/api/market/summary?cities=Pune&start=bad-date").status_code, 400)
        self.assertEqual(self.client.post("/api/market/xgboost-forecast", json={"city": "Pune", "commodity": "Onion", "days": "abc"}).status_code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
