from flask import Flask, jsonify, request

from app.config import Config
from app.routes import api_bp, main_bp


def create_app(config_object: type[Config] = Config) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_object)

    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)

    @app.errorhandler(413)
    def handle_file_too_large(_err):
        max_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        message = f"Uploaded file exceeds the {max_mb} MB size limit."
        if request.path.startswith("/api/"):
            return jsonify({"error": message}), 413
        return message, 413

    @app.errorhandler(404)
    def handle_not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint not found."}), 404
        return "Page not found.", 404

    @app.errorhandler(500)
    def handle_internal_error(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "An unexpected server error occurred."}), 500
        return "An unexpected server error occurred.", 500

    return app
