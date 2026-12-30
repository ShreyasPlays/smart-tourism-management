"""
Smart Tourism Management System - Flask application entry point.

    cd backend
    pip install -r requirements.txt
    python init_db.py          # once: creates the MySQL database with sample data
    python app.py              # http://localhost:5000

The same server hosts the REST API (/api/...) and the frontend (HTML/CSS/JS
from ../frontend), so there are no CORS problems during development.
"""
import logging
import os
from logging.handlers import RotatingFileHandler

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from config import Config
from models.db import init_engine
from routes import admin, auth, bookings, chatbot, explore, recommendations, reviews, trips
from utils.errors import register_error_handlers


def setup_logging(app):
    os.makedirs(os.path.dirname(Config.LOG_FILE), exist_ok=True)
    handler = RotatingFileHandler(Config.LOG_FILE, maxBytes=1_000_000, backupCount=3)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger = logging.getLogger("smart_tourism")
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    logger.addHandler(logging.StreamHandler())

    @app.after_request
    def log_request(resp):
        if request.path.startswith("/api/"):
            logger.info("%s %s -> %s", request.method, request.path, resp.status_code)
        return resp


def create_app(database_url=None):
    app = Flask(__name__, static_folder=None)
    app.config["SECRET_KEY"] = Config.SECRET_KEY
    app.config["JSON_SORT_KEYS"] = False
    app.json.sort_keys = False
    CORS(app, resources={r"/api/*": {"origins": "*"}})   # lets you open the HTML via Live Server too

    init_engine(database_url)
    for module in (auth, explore, trips, recommendations, bookings, reviews, admin, chatbot):
        app.register_blueprint(module.bp)
    register_error_handlers(app)
    setup_logging(app)

    @app.after_request
    def no_stale_responses(resp):
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store, max-age=0"
        elif Config.DEBUG:
            resp.headers["Cache-Control"] = "no-store, max-age=0"
        return resp

    # ---------------- frontend (static files) ----------------
    @app.get("/")
    def index():
        return send_from_directory(Config.FRONTEND_DIR, "index.html")

    @app.get("/<path:path>")
    def static_files(path):
        if path.startswith("api/"):
            return jsonify({"error": "API endpoint not found"}), 404
        full = os.path.join(Config.FRONTEND_DIR, path)
        if os.path.isdir(full):
            path = os.path.join(path, "index.html")
        elif not os.path.exists(full) and os.path.exists(full + ".html"):
            path += ".html"
        return send_from_directory(Config.FRONTEND_DIR, path)

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=Config.PORT, debug=Config.DEBUG)
