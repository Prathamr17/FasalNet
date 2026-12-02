"""
OTP Routes
Handles OTP signup verification and password reset
"""
from flask import Blueprint, request, jsonify
import psycopg2
from services.otp_service import get_otp_service
from helpers.password_reset_helper import PasswordResetHelper
from utils.auth_helpers import is_valid_10_digit_phone, normalize_email, normalize_phone
from utils.db import query
from utils.i18n import get_request_language, normalize_language
from utils.roles import PUBLIC_SIGNUP_ROLES
from werkzeug.security import generate_password_hash
from flask_jwt_extended import create_access_token
import logging

logger = logging.getLogger(__name__)

otp_bp = Blueprint("otp", __name__, url_prefix="/api/otp")
otp_service = get_otp_service()


@otp_bp.route("/send", methods=["POST"])
def send_otp():
    """
    Send OTP to email
    Body: { "email": "user@example.com", "purpose": "SIGNUP" or "FORGOT_PASSWORD" }
    """
    try:
        data = request.get_json(silent=True) or {}
        email = normalize_email(data.get("email", "")) or ""
        purpose = (data.get("purpose") or "SIGNUP").strip().upper()
        
        if not email:
            return jsonify({"error": "Email is required"}), 400
        
        if purpose not in ["SIGNUP", "FORGOT_PASSWORD"]:
            return jsonify({"error": "Invalid purpose"}), 400
        
        # For signup, check if email already exists
        if purpose == "SIGNUP":
            existing_user = query(
                "SELECT id FROM users WHERE LOWER(email)=LOWER(%s)",
                (email,),
                fetchone=True
            )
            if existing_user:
                return jsonify({"error": "Email already registered"}), 409
        
        # For password reset, check if email exists
        if purpose == "FORGOT_PASSWORD":
            user = query(
                "SELECT id FROM users WHERE LOWER(email)=LOWER(%s)",
                (email,),
                fetchone=True
            )
            if not user:
                # Don't reveal if email exists or not
                return jsonify({"message": "If email exists, OTP will be sent"}), 200
        
        # Send OTP
        success, message = otp_service.send_otp(email, purpose)
        
        if success:
            return jsonify({"message": message}), 200
        else:
            return jsonify({"error": message}), 400
            
    except Exception as e:
        logger.error(f"Send OTP error: {str(e)}")
        return jsonify({"error": "Failed to send OTP"}), 500


@otp_bp.route("/verify", methods=["POST"])
def verify_otp():
    """
    Verify OTP
    Body: { "email": "user@example.com", "otp": "123456", "purpose": "SIGNUP" or "FORGOT_PASSWORD" }
    """
    try:
        data = request.get_json(silent=True) or {}
        email = data.get("email", "").strip()
        otp = data.get("otp", "").strip()
        purpose = data.get("purpose", "SIGNUP").upper()
        
        if not email or not otp:
            return jsonify({"error": "Email and OTP required"}), 400
        
        # Verify OTP
        success, message = otp_service.verify_otp(email, otp, purpose)
        
        if success:
            return jsonify({"message": message, "verified": True}), 200
        else:
            return jsonify({"error": message, "verified": False}), 400
            
    except Exception as e:
        logger.error(f"Verify OTP error: {str(e)}")
        return jsonify({"error": "OTP verification failed"}), 500


@otp_bp.route("/signup-with-otp", methods=["POST"])
def signup_with_otp():
    """
    Complete signup with OTP verification
    Body: {
        "name": "John",
        "phone": "1234567890",
        "email": "john@example.com",
        "password": "password123",
        "otp": "123456",
        "role": "farmer"
    }
    """
    try:
        data = request.get_json(silent=True) or {}
        
        # Validate required fields
        required = ["name", "phone", "email", "password", "otp", "role"]
        for field in required:
            if not data.get(field):
                return jsonify({"error": f"Missing required field: {field}"}), 400
        
        email = normalize_email(data["email"]) or ""
        otp = str(data["otp"]).strip()
        name = str(data["name"]).strip()
        phone = normalize_phone(data["phone"])
        password = str(data["password"])

        if not name or not email:
            return jsonify({"error": "Valid name and email are required"}), 400
        if not is_valid_10_digit_phone(phone):
            return jsonify({"error": "Valid 10-digit phone number is required"}), 400
        if len(password) < 6 or len(password) > 128:
            return jsonify({"error": "Password must be between 6 and 128 characters"}), 400

        role = data["role"]
        if not isinstance(role, str) or role.strip().lower() not in PUBLIC_SIGNUP_ROLES:
            return jsonify({"error": "Invalid signup role"}), 400
        role = role.strip().lower()

        # Verify OTP first
        success, message = otp_service.verify_otp(email, otp, "SIGNUP")
        if not success:
            return jsonify({"error": f"OTP verification failed: {message}"}), 400
        
        # Check if user already exists
        if query("SELECT id FROM users WHERE LOWER(email)=LOWER(%s)", (email,), fetchone=True):
            return jsonify({"error": "Email already registered"}), 409
        
        if query("SELECT id FROM users WHERE phone=%s", (phone,), fetchone=True):
            return jsonify({"error": "Phone already registered"}), 409
        
        # Create user
        try:
            user = query(
                """INSERT INTO users (name, phone, email, password_hash, role, language, district, state)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                   RETURNING id, name, phone, email, role, language, district, state, created_at""",
                (
                    name,
                    phone,
                    email,
                    generate_password_hash(password),
                    role,
                    normalize_language(data.get("language") or get_request_language(request, data), "en"),
                    (data.get("district") or "").strip() or None,
                    (data.get("state") or "Maharashtra").strip() or "Maharashtra",
                ),
                commit=True
            )
        except psycopg2.IntegrityError:
            return jsonify({"error": "Phone number or email already registered"}), 409
        
        if not user:
            return jsonify({"error": "User creation failed"}), 500
        
        # Create JWT token
        token = create_access_token(
            identity=str(user["id"]),
            additional_claims={"role": user["role"], "name": user["name"]}
        )
        
        # If operator, create their cold storage
        if role == "operator":
            storage_name     = (data.get("storage_name") or "").strip()
            capacity         = data.get("storage_capacity")
            lat              = data.get("storage_lat")
            lon              = data.get("storage_lon")
            storage_address  = (data.get("storage_address") or "").strip()
            storage_district = (data.get("storage_district") or data.get("district") or "").strip()
            storage_state    = (data.get("storage_state") or data.get("state") or "Maharashtra").strip()

            if storage_name and capacity:
                try:
                    cap_val = float(capacity)
                    if cap_val > 0:
                        lat_val = float(lat) if lat not in (None, "") else 20.0
                        lon_val = float(lon) if lon not in (None, "") else 75.0
                        query(
                            """INSERT INTO storages
                                 (operator_id, name, total_capacity_kg, available_capacity_kg,
                                  lat, lon, address, district, state, status, verified)
                               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'available', true)""",
                            (
                                user["id"], storage_name,
                                cap_val, cap_val,
                                lat_val, lon_val,
                                storage_address or None,
                                storage_district or None,
                                storage_state or "Maharashtra",
                            ),
                            commit=True
                        )
                except Exception as se:
                    logger.warning(f"Storage creation failed for operator {user['id']}: {se}")

        # Send welcome email
        otp_service.send_notification(
            email,
            "Welcome to FasalNet",
            f"Hello {user['name']}, your account has been successfully created. Welcome to FasalNet!"
        )
        
        # Prepare response
        user_dict = {k: v for k, v in user.items() if k != "password_hash"}
        if hasattr(user_dict.get("created_at"), "isoformat"):
            user_dict["created_at"] = user_dict["created_at"].isoformat()
        
        logger.info(f"User signup successful with OTP: {email}")
        return jsonify({
            "message": "Signup successful",
            "token": token,
            "user": user_dict
        }), 201
        
    except Exception as e:
        logger.error(f"Signup with OTP error: {str(e)}")
        return jsonify({"error": "Signup failed"}), 500


@otp_bp.route("/reset-password", methods=["POST"])
def reset_password():
    """
    Reset password with OTP verification
    Body: { "email": "user@example.com", "otp": "123456", "new_password": "newpass123" }
    """
    try:
        data = request.get_json(silent=True) or {}
        
        # Validate required fields
        if not data.get("email") or not data.get("otp") or not data.get("new_password"):
            return jsonify({"error": "Email, OTP, and new password required"}), 400
        
        email = normalize_email(data["email"]) or ""
        otp = str(data["otp"]).strip()
        new_password = data["new_password"]
        
        # Validate password strength
        is_valid, msg = PasswordResetHelper.validate_password_strength(new_password)
        if not is_valid:
            return jsonify({"error": msg}), 400
        
        # Reset password
        success, message = PasswordResetHelper.reset_password(email, otp, new_password)
        
        if success:
            # Send confirmation email
            user = query(
                "SELECT name FROM users WHERE email=%s",
                (email,),
                fetchone=True
            )
            if user:
                otp_service.send_notification(
                    email,
                    "Password Reset Successful",
                    f"Hello {user['name']}, your password has been reset successfully. If you did not do this, please contact support."
                )
            
            logger.info(f"Password reset successful: {email}")
            return jsonify({"message": message}), 200
        else:
            return jsonify({"error": message}), 400
            
    except Exception as e:
        logger.error(f"Reset password error: {str(e)}")
        return jsonify({"error": "Password reset failed"}), 500
