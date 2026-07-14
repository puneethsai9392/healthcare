"""
MediAssist AI — Flask application entry point.

Wires together the NLP pipeline, API route blueprints, and static
frontend serving. Run with:

    python app.py

The first request will trigger a one-time download/load of the
HuggingFace zero-shot classification model (~1.6GB) and the spaCy model.
"""

import logging
import time

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from config import Config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_app() -> Flask:
    """Application factory: builds and configures the Flask app."""
    app = Flask(
        __name__,
        static_folder=Config.FRONTEND_DIR,
        static_url_path="",
    )
    app.config.from_object(Config)

    CORS(app, origins=Config.CORS_ORIGINS)

    # --- Initialise the NLP pipeline once at startup ---
    # Imported here (not at module load time) so route blueprints can be
    # registered before the potentially slow model download/load begins.
    from services.nlp_pipeline import NLPPipeline

    logger.info("Loading NLP pipeline (this may take ~30s on first run)…")
    start = time.time()
    app.config["NLP_PIPELINE"] = NLPPipeline()
    logger.info("NLP pipeline ready in %.2fs", time.time() - start)

    # --- Register API blueprints ---
    from routes.chat import chat_bp
    from routes.records import records_bp
    from routes.analytics import analytics_bp

    app.register_blueprint(chat_bp)
    app.register_blueprint(records_bp)
    app.register_blueprint(analytics_bp)

    # --- Health check ---
    @app.route("/api/health", methods=["GET"])
    def health():
        pipeline_ready = app.config.get("NLP_PIPELINE") is not None
        return jsonify({
            "status": "ok",
            "model_loaded": pipeline_ready,
            "model_name": Config.MODEL_NAME,
            "spacy_model": Config.SPACY_MODEL,
        }), 200

    # --- Error handlers ---
    @app.errorhandler(404)
    def not_found(e):
        # For non-API routes, fall back to the SPA's index.html
        return app.send_static_file("index.html")

    @app.errorhandler(500)
    def server_error(e):
        logger.exception("Unhandled server error")
        return jsonify({"error": "Internal server error."}), 500

    # --- Serve the frontend SPA ---
    @app.route("/")
    def index():
        return send_from_directory(Config.FRONTEND_DIR, "index.html")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
