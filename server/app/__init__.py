import os
import secrets
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, jsonify
from datetime import timedelta
from pymysql import MySQLError
from werkzeug.exceptions import HTTPException
from app.config.database import close_database, create_tables
from app.middleware.auth import initialize_session

# Root configuration takes priority; the backend file supplies missing values.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

def create_app(config=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      PERMANENT_SESSION_LIFETIME=timedelta(days=365), MAX_CONTENT_LENGTH=256 * 1024)
    if config:
        app.config.update(config)
    app.before_request(initialize_session)
    app.teardown_appcontext(close_database)
    from app.routes.chat_routes import bp as chat_bp
    app.register_blueprint(chat_bp)

    @app.cli.command("init-db")
    def init_db():
        create_tables()
        print("Database tables initialized.")

    from app.services.openrouter_service import ProviderError
    @app.errorhandler(ProviderError)
    def provider_error(error):
        app.logger.error("Chat completion failed: %s", error)
        return jsonify(error=str(error)), 502

    @app.errorhandler(MySQLError)
    def database_error(error):
        app.logger.error("Database operation failed (%s)", type(error).__name__)
        return jsonify(error="Could not save or load your conversation. Please try again."), 503

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    return app
