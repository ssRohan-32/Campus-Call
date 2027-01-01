from pathlib import Path
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS

from .config import Config
from .db import health_check, init_pool
from .errors import register_error_handlers


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization", "X-CSRF-Token"],
    )

    init_pool(app.config["DATABASE_URL"])
    register_error_handlers(app)

    from .routes.admin import admin_bp
    from .routes.moderation import moderation_bp
    from .routes.public import public_bp
    from .routes.rewards import rewards_bp
    from .routes.tasks import tasks_bp
    from .routes.users import users_bp
    from .security.routes.authentication_routes import auth_bp
    from .security.routes.security_routes import security_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(security_bp)
    app.register_blueprint(public_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(rewards_bp)
    app.register_blueprint(moderation_bp)
    app.register_blueprint(admin_bp)

    @app.get("/api/health")
    def health():
        db_ok = health_check()
        return (
            jsonify({"status": "ok" if db_ok else "degraded", "database": db_ok}),
            200 if db_ok else 503,
        )

    @app.get("/api/uploads/<subdir>/<filename>")
    def serve_upload(subdir: str, filename: str):
        # Sensitive task & submission attachments MUST be served via authenticated /api/security/files/<file_id>
        if subdir in {"tasks", "submissions"}:
            return (
                jsonify({"error": "Direct public access to protected attachments is disabled. Use authenticated download."}),
                403,
            )
        if subdir not in {"rewards", "avatars"}:
            return jsonify({"error": "Invalid upload folder."}), 404
        target_dir = Path(app.config["UPLOAD_FOLDER"]) / subdir
        return send_from_directory(str(target_dir), filename)

    return app
