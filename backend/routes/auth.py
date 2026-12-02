"""
routes/auth.py — Authentication Routes
======================================
Endpoints:
  POST /api/auth/signup         – register new user
  POST /api/auth/login          – phone + password login
  POST /api/auth/logout         – stateless session logout acknowledgement
  GET  /api/auth/me             – current user profile (JWT required)
  POST /api/auth/google         – Google OAuth token verification
  POST /api/auth/google-login   – alias for Google OAuth
"""
import logging
import os
import secrets
import uuid

import psycopg2
import requests as http_requests
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash

from utils.auth_helpers import (
    is_valid_10_digit_phone,
    normalize_email,
    normalize_phone,
    safe_check_password,
)
from utils.db import query
from utils.i18n import get_request_language, normalize_language
from utils.roles import PUBLIC_SIGNUP_ROLES

logger = logging.getLogger("fasalnet.routes.auth")
auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _safe_user(u: dict) -> dict:
    out = dict(u)
    out.pop("password_hash", None)
    for k, v in list(out.items()):
        if hasattr(v, "isoformat"):
            out[k] = v.isoformat()
    return out


def _generate_unique_placeholder_phone() -> str:
    for _ in range(10):
        candidate = "9" + "".join(secrets.choice("0123456789") for _ in range(9))
        if not query("SELECT id FROM users WHERE phone=%s", (candidate,), fetchone=True):
            return candidate
    raise RuntimeError("Unable to allocate unique placeholder phone")


# ── Signup ──────────────────────────────────────────────────────────
@auth_bp.route("/signup", methods=["POST"])
def signup():
    req_id = uuid.uuid4().hex[:8]
    data = request.get_json(silent=True) or {}
    name     = (data.get("name") or "").strip()
    phone    = normalize_phone(data.get("phone"))
    email    = normalize_email(data.get("email"))
    password = data.get("password") or ""
    role     = (data.get("role") or "farmer").strip().lower()
    district = (data.get("district") or "").strip() or None
    state    = (data.get("state") or "Maharashtra").strip() or "Maharashtra"
    lang     = normalize_language(data.get("language") or get_request_language(request, data), "en")

    if not name or not phone or not password:
        return jsonify({"error": "Name, phone, and password are required"}), 400
    if not is_valid_10_digit_phone(phone):
        return jsonify({"error": "Valid 10-digit phone number is required"}), 400
    if len(password) < 6 or len(password) > 128:
        return jsonify({"error": "Password must be between 6 and 128 characters"}), 400
    if role not in PUBLIC_SIGNUP_ROLES:
        return jsonify({"error": "Invalid signup role"}), 400

    if query("SELECT id FROM users WHERE phone = %s", (phone,), fetchone=True):
        return jsonify({"error": "Phone number already registered"}), 409

    if email and query("SELECT id FROM users WHERE LOWER(email) = LOWER(%s)", (email,), fetchone=True):
        return jsonify({"error": "Email already registered"}), 409

    pw_hash = generate_password_hash(password)
    try:
        user = query(
            """INSERT INTO users (name, phone, email, password_hash, role, district, state, language)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING id, name, phone, email, role, district, state, language, created_at""",
            (name, phone, email, pw_hash, role, district, state, lang),
            commit=True,
        )
    except psycopg2.IntegrityError:
        return jsonify({"error": "Phone number or email already registered"}), 409
    except Exception:
        logger.exception("[Req %s] Signup database error", req_id)
        return jsonify({"error": "Signup failed. Please try again.", "request_id": req_id}), 500

    if not user:
        return jsonify({"error": "User creation failed", "request_id": req_id}), 500

    token = create_access_token(
        identity=str(user["id"]),
        additional_claims={"role": user["role"], "name": user["name"]},
    )
    logger.info("[Req %s] User signup success: id=%s role=%s", req_id, user["id"], user["role"])
    return jsonify({"token": token, "user": _safe_user(user)}), 201


# ── Login ───────────────────────────────────────────────────────────
@auth_bp.route("/login", methods=["POST"])
def login():
    req_id = uuid.uuid4().hex[:8]
    data      = request.get_json(silent=True) or {}
    raw_phone = (data.get("phone") or "").strip()
    phone     = normalize_phone(raw_phone)
    password  = data.get("password") or ""

    if not raw_phone or not password:
        return jsonify({"error": "Phone and password are required"}), 400

    try:
        user = query(
            "SELECT * FROM users WHERE phone = %s OR phone = %s LIMIT 1",
            (phone, raw_phone),
            fetchone=True,
        )
    except Exception:
        logger.exception("[Req %s] Login database error", req_id)
        return jsonify({"error": "Authentication service temporarily unavailable.", "request_id": req_id}), 500

    if not user or not safe_check_password(user.get("password_hash"), password):
        logger.info("[Req %s] Login rejected (invalid credentials)", req_id)
        return jsonify({"error": "Invalid phone number or password"}), 401

    token = create_access_token(
        identity=str(user["id"]),
        additional_claims={"role": user["role"], "name": user["name"]},
    )
    logger.info("[Req %s] Login success: id=%s role=%s", req_id, user["id"], user["role"])
    return jsonify({"token": token, "user": _safe_user(user)}), 200


# ── Logout ──────────────────────────────────────────────────────────
@auth_bp.route("/logout", methods=["POST"])
def logout():
    return jsonify({"message": "Logged out"}), 200


# ── Me (Current User) ────────────────────────────────────────────────
@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    uid = get_jwt_identity()
    try:
        uid_int = int(uid)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid authentication token."}), 401

    user = query(
        "SELECT id, name, phone, email, role, district, state, language, created_at FROM users WHERE id = %s",
        (uid_int,), fetchone=True
    )
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"user": _safe_user(user)}), 200


# ── Google OAuth ───────────────────────────────────────────────────
@auth_bp.route("/google", methods=["POST"])
@auth_bp.route("/google-login", methods=["POST"])
def google_auth():
    """
    Verify a Google ID-token received from the frontend Sign-In SDK.
    Creates a new user on first sign-in; returns JWT otherwise.

    Body: { "id_token": "<google_id_token>", "role": "farmer" }
    """
    req_id  = uuid.uuid4().hex[:8]
    data    = request.get_json(silent=True) or {}
    id_tok  = data.get("id_token", "")
    role    = data.get("role", "farmer")

    if not id_tok or not isinstance(id_tok, str):
        return jsonify({"error": "id_token required"}), 400
    if isinstance(role, str):
        role = role.strip().lower()
    if role == "admin":
        return jsonify({"error": "Invalid signup role"}), 400
    if not isinstance(role, str) or role not in PUBLIC_SIGNUP_ROLES:
        role = "farmer"

    client_id = os.getenv("GOOGLE_CLIENT_ID") or os.getenv("REACT_APP_GOOGLE_CLIENT_ID", "")
    if not client_id:
        logger.error("[Req %s] GOOGLE_CLIENT_ID not configured", req_id)
        return jsonify({"error": "Google sign-in is unavailable", "request_id": req_id}), 503

    # Verify with Google's tokeninfo endpoint
    try:
        resp = http_requests.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": id_tok},
            timeout=10
        )
    except http_requests.RequestException:
        logger.warning("[Req %s] Google tokeninfo verification network error", req_id)
        return jsonify({"error": "Failed to verify Google token", "request_id": req_id}), 502

    if resp.status_code != 200:
        return jsonify({"error": "Invalid or expired Google token"}), 401

    info = resp.json()

    if info.get("aud") != client_id:
        return jsonify({"error": "Token audience mismatch"}), 401
    if info.get("email_verified") not in (True, "true"):
        return jsonify({"error": "Google email is not verified"}), 401

    email = normalize_email(info.get("email", ""))
    name  = (info.get("name") or "Google User").strip()

    if not email:
        return jsonify({"error": "No email returned from Google token"}), 400

    # Find or create user (case-insensitive email lookup)
    user = query("SELECT * FROM users WHERE LOWER(email)=LOWER(%s) LIMIT 1", (email,), fetchone=True)

    if not user:
        try:
            fake_phone = _generate_unique_placeholder_phone()
            lang = get_request_language(request, data)
            user = query(
                """INSERT INTO users (name, phone, email, password_hash, role, language)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   RETURNING id, name, phone, email, role, language, district, state, created_at""",
                (name, fake_phone, email,
                 generate_password_hash(secrets.token_urlsafe(32)), role, lang),
                commit=True
            )
        except psycopg2.IntegrityError:
            user = query("SELECT * FROM users WHERE LOWER(email)=LOWER(%s) LIMIT 1", (email,), fetchone=True)
        except Exception:
            logger.exception("[Req %s] Google user creation failed", req_id)
            return jsonify({"error": "User creation failed", "request_id": req_id}), 500

    if not user:
        return jsonify({"error": "User creation failed", "request_id": req_id}), 500

    token = create_access_token(
        identity=str(user["id"]),
        additional_claims={"role": user["role"], "name": user["name"]}
    )
    logger.info("[Req %s] Google login success: id=%s role=%s", req_id, user["id"], user["role"])
    return jsonify({"token": token, "user": _safe_user(user)}), 200
