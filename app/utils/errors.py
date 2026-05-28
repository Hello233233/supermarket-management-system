"""Application-specific error types and handlers."""

from __future__ import annotations

from http import HTTPStatus

from flask import jsonify, render_template, request


class AppError(Exception):
    """Base application error with an HTTP status code."""

    status_code = HTTPStatus.BAD_REQUEST

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = HTTPStatus(status_code)


class ValidationError(AppError):
    status_code = HTTPStatus.BAD_REQUEST


class AuthenticationError(AppError):
    status_code = HTTPStatus.UNAUTHORIZED


class AuthorizationError(AppError):
    status_code = HTTPStatus.FORBIDDEN


class NotFoundError(AppError):
    status_code = HTTPStatus.NOT_FOUND


class ConflictError(AppError):
    status_code = HTTPStatus.CONFLICT


class DatabaseOperationError(AppError):
    status_code = HTTPStatus.INTERNAL_SERVER_ERROR


def _expects_json() -> bool:
    return (
        request.path.startswith("/api/")
        or request.is_json
        or "application/json" in request.headers.get("Accept", "")
    )


def register_error_handlers(app) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        if _expects_json():
            return jsonify({"error": error.message}), int(error.status_code)
        return (
            render_template(
                "base.html",
                page_title="错误",
                error_message=error.message,
            ),
            int(error.status_code),
        )

    @app.errorhandler(404)
    def handle_not_found(_error):
        message = "未找到请求的页面。"
        if _expects_json():
            return jsonify({"error": message}), 404
        return render_template("base.html", page_title="页面不存在", error_message=message), 404
