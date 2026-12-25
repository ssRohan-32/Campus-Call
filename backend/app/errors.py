from flask import jsonify
from werkzeug.exceptions import HTTPException
import psycopg


class AppError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = "BAD_REQUEST", details=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


class ValidationError(AppError):
    def __init__(self, message: str, details=None):
        super().__init__(message, 400, "VALIDATION_ERROR", details)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required"):
        super().__init__(message, 401, "UNAUTHORIZED")


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission to perform this action"):
        super().__init__(message, 403, "FORBIDDEN")


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, 404, "NOT_FOUND")


class ConflictError(AppError):
    def __init__(self, message: str = "Operation conflicts with current state"):
        super().__init__(message, 409, "CONFLICT")


def register_error_handlers(app):
    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        payload = {
            "error": err.message,
            "code": err.code,
        }
        if err.details is not None:
            payload["details"] = err.details
        return jsonify(payload), err.status_code

    @app.errorhandler(psycopg.errors.UniqueViolation)
    def handle_unique_violation(err):
        app.logger.warning("UniqueViolation: %s", err)
        return jsonify({"error": "A record with this unique value already exists.", "code": "DUPLICATE"}), 409

    @app.errorhandler(psycopg.errors.CheckViolation)
    def handle_check_violation(err):
        app.logger.warning("CheckViolation: %s", err)
        return jsonify({"error": "Input violates a database integrity rule.", "code": "INTEGRITY_ERROR"}), 400

    @app.errorhandler(psycopg.errors.ForeignKeyViolation)
    def handle_fk_violation(err):
        app.logger.warning("ForeignKeyViolation: %s", err)
        return jsonify({"error": "Referenced record does not exist or is in use.", "code": "REFERENCE_ERROR"}), 409

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        message = err.description or err.name
        if err.code == 413:
            message = f"Uploaded file is too large (max {app.config.get('MAX_UPLOAD_MB', 5)} MB)."
        return jsonify({"error": message, "code": err.name.upper().replace(" ", "_")}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        app.logger.exception("Unhandled exception: %s", err)
        return jsonify({"error": "An unexpected server error occurred.", "code": "INTERNAL_ERROR"}), 500
