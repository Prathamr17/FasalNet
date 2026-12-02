"""
FasalNet v11 — Flask Application Entry Point
New in v11:
  - Market Forecast v3 endpoints (7/14-day forecasts + 30/60-day trends)
  - Masked model details for confidentiality
New in v10:
  - Market Intelligence blueprint (ARIMA data layer from Neon DB)
  - Auto daily sync via APScheduler at 07:00 IST
  - All v9 modules retained unchanged
"""
import os, logging, uuid, re
from dotenv import load_dotenv

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_ENV_PATH = os.path.join(_BASE_DIR, ".env")
if os.path.exists(_ENV_PATH):
    load_dotenv(_ENV_PATH)
else:
    load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager

from settings import Config
from utils import db as database

from routes.auth        import auth_bp
from routes.farmer      import farmer_bp
from routes.booking     import booking_bp
from routes.operator    import operator_bp
from routes.customer    import customer_bp
from routes.settings    import settings_bp
from routes.delivery    import delivery_bp
from routes.otp         import otp_bp
from routes.ml          import ml_bp
from routes.market_data import market_bp   # ── v10
from routes.market_forecast_v3 import forecast_v3_bp  # ── v3 NEW ⭐
from routes.weather     import weather_bp      # ── Real-Time Open-Meteo Weather 🌦️
from routes.ai_advisor  import ai_bp           # ── Part 3: RAG + LLM Agricultural Advisor 🤖


def _start_scheduler(app):
    """Daily sync at 07:00 IST — runs inside Flask process."""
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger
        import pytz
        from datetime import date, timedelta

        IST = pytz.timezone("Asia/Kolkata")
        DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("DB_URL") or getattr(Config, "DATABASE_URL", "")

        def daily_sync():
            with app.app_context():
                logging.getLogger(__name__).info("⏰ Daily market sync starting…")
                try:
                    from fetcher import sync as fetcher_sync
                    fetcher_sync(
                        DATABASE_URL,
                        start_date=(date.today() - timedelta(days=7)).isoformat(),
                        end_date=date.today().isoformat(),
                    )
                except Exception as exc:
                    logging.getLogger(__name__).error("Daily sync error: %s", exc)

        scheduler = BackgroundScheduler(timezone=IST)
        scheduler.add_job(
            daily_sync,
            trigger=CronTrigger(hour=7, minute=0, timezone=IST),
            id="daily_market_sync",
            replace_existing=True,
        )
        scheduler.start()
        logging.getLogger(__name__).info("Scheduler started — daily sync at 07:00 IST")
    except ImportError:
        logging.getLogger(__name__).warning(
            "APScheduler not installed — auto-sync disabled. "
            "Use POST /api/market/refresh for manual sync."
        )


def create_app(cfg=Config) -> Flask:
    app = Flask(__name__)
    app.config["JWT_SECRET_KEY"]           = os.getenv("JWT_SECRET_KEY") or cfg.JWT_SECRET_KEY
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = cfg.JWT_ACCESS_TOKEN_EXPIRES

    jwt = JWTManager(app)

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({"error": "Session expired. Please sign in again."}), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(reason):
        return jsonify({"error": "Invalid authentication token."}), 401

    @jwt.unauthorized_loader
    def missing_token_callback(reason):
        return jsonify({"error": "Authentication required."}), 401

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        return jsonify({"error": "Token has been revoked."}), 401

    cors_raw = os.getenv("CORS_ORIGINS") or cfg.CORS_ORIGINS
    cors_origins = (
        cors_raw.split(",")
        if isinstance(cors_raw, str)
        else list(cors_raw or [])
    )
    # Always allow Vercel production & preview deployments plus local dev even if CORS_ORIGINS env var only lists localhost
    default_origins = [
        "https://fasal-net.vercel.app",
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ]
    origins = [re.compile(r"^https://.*\.vercel\.app$")]
    seen = set()
    for origin in [o.strip() for o in cors_origins if isinstance(o, str) and o.strip()] + default_origins:
        if origin not in seen:
            seen.add(origin)
            origins.append(origin)
    CORS(
        app,
        resources={r"/api/*": {"origins": origins}},
        allow_headers=["Content-Type", "Authorization", "X-Language", "Accept-Language"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        supports_credentials=True,
    )

    database.init_app(app)

    for bp in [
        auth_bp, farmer_bp, booking_bp, operator_bp,
        customer_bp, settings_bp, delivery_bp, otp_bp,
        ml_bp,           # v9  — unchanged
        market_bp,       # v10 — ARIMA data layer
        forecast_v3_bp,  # v3  — NEW v3 endpoints ⭐
        weather_bp,      # Weather & Climate (Open-Meteo) 🌦️
        ai_bp,           # RAG + LLM Agricultural Advisor 🤖
    ]:
        app.register_blueprint(bp)

    # Start APScheduler only in main process (not reloader child)
    if os.environ.get("WERKZEUG_RUN_MAIN") != "false":
        _start_scheduler(app)

    @app.route("/health")
    def health():
        return jsonify({
            "status":  "ok",
            "service": "FasalNet API v11",
            "modules": [
                "farmer", "operator", "customer", "delivery",
                "booking", "payment", "settings",
                "email_otp", "ml_predictions",
                "market_intelligence",   # v10
                "market_forecast_v3",    # NEW v11 ⭐
                "weather_and_climate",   # Open-Meteo Real-Time
                "ai_agricultural_advisor", # RAG + LLM Advisory
            ],
        }), 200

    @app.route("/")
    def root():
        return jsonify({"message": "FasalNet API v11"}), 200

    @app.errorhandler(404)
    def not_found(e):  return jsonify({"error": "Not found"}), 404

    @app.errorhandler(500)
    def server_err(e):
        req_id = uuid.uuid4().hex[:8]
        logging.getLogger(__name__).exception("[Req %s] Unhandled server error", req_id)
        return jsonify({"error": "Internal server error", "request_id": req_id}), 500

    @app.after_request
    def _localize_api_json(response):
        try:
            if response.is_json:
                from flask import request as flask_request
                from utils.i18n import get_request_language, localize_json_payload
                lang = get_request_language(flask_request)
                if lang != "en":
                    data = response.get_json(silent=True)
                    if isinstance(data, dict) and ("error" in data or "message" in data):
                        localized = localize_json_payload(data, lang)
                        response.set_data(app.json.dumps(localized))
        except Exception:
            pass
        return response

    return app


app = create_app()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, use_reloader=False, threaded=True)
