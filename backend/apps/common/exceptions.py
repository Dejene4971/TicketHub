"""
Consistent API exception handling and domain exceptions.

Every error response follows:
    {"error": {"code": "STRING_CODE", "message": "Human readable", "details": {...}}}
"""

import logging
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    MethodNotAllowed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class ApplicationError(Exception):
    """Base exception for business-rule failures raised by the service layer."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    default_code: str = "APPLICATION_ERROR"
    default_message: str = "A business rule error occurred."

    def __init__(
        self,
        message: str | None = None,
        code: str | None = None,
        details: dict[str, Any] | None = None,
        status_code: int | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.code = code or self.default_code
        self.details = details or {}
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.message)


class ValidationDomainError(ApplicationError):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "VALIDATION_ERROR"
    default_message = "Validation failed."


class PermissionDeniedDomainError(ApplicationError):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "FORBIDDEN"
    default_message = "You do not have permission to perform this action."


class NotFoundDomainError(ApplicationError):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "NOT_FOUND"
    default_message = "The requested resource was not found."


class ConflictError(ApplicationError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "CONFLICT"
    default_message = "The operation conflicts with the current resource state."


def _build_error_payload(
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details if details is not None else {},
        }
    }


def _normalize_drf_details(data: Any) -> dict[str, Any]:
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        return {"non_field_errors": data}
    return {"detail": str(data)}


def _extract_code_and_message(exc: APIException, response_data: Any) -> tuple[str, str]:
    if isinstance(exc, ValidationError):
        return "VALIDATION_ERROR", "Validation failed."
    if isinstance(exc, NotAuthenticated):
        return "UNAUTHENTICATED", "Authentication credentials were not provided."
    if isinstance(exc, AuthenticationFailed):
        return "AUTHENTICATION_FAILED", str(exc.detail)
    if isinstance(exc, PermissionDenied):
        raw_code = exc.get_codes()
        code = (
            raw_code.upper()
            if isinstance(raw_code, str) and raw_code != "permission_denied"
            else "FORBIDDEN"
        )
        return code, str(exc.detail)
    if isinstance(exc, (NotFound, Http404)):
        return "NOT_FOUND", "The requested resource was not found."
    if isinstance(exc, MethodNotAllowed):
        return "METHOD_NOT_ALLOWED", str(exc.detail)
    if isinstance(exc, Throttled):
        return "THROTTLED", str(exc.detail)

    raw_code = exc.get_codes()
    code = raw_code.upper() if isinstance(raw_code, str) else "API_ERROR"
    if isinstance(response_data, dict) and "detail" in response_data:
        message = str(response_data["detail"])
    else:
        message = str(exc.detail)
    return code, message


def custom_exception_handler(
    exc: Exception,
    context: dict[str, Any],
) -> Response:
    """Return all API errors in a consistent JSON error envelope."""
    if isinstance(exc, ApplicationError):
        return Response(
            _build_error_payload(exc.code, exc.message, exc.details),
            status=exc.status_code,
        )

    if isinstance(exc, DjangoValidationError):
        details = (
            exc.message_dict
            if hasattr(exc, "message_dict")
            else {"non_field_errors": exc.messages}
        )
        return Response(
            _build_error_payload("VALIDATION_ERROR", "Validation failed.", details),
            status=status.HTTP_400_BAD_REQUEST,
        )

    response = exception_handler(exc, context)
    if response is not None:
        if isinstance(exc, Http404):
            code, message = "NOT_FOUND", "The requested resource was not found."
            details: dict[str, Any] = {}
        elif isinstance(exc, APIException):
            code, message = _extract_code_and_message(exc, response.data)
            details = (
                _normalize_drf_details(response.data)
                if isinstance(exc, ValidationError)
                else {}
            )
        else:
            code = "ERROR"
            message = "Request failed."
            details = _normalize_drf_details(response.data)

        response.data = _build_error_payload(code, message, details)
        return response

    logger.exception("Unhandled server exception", exc_info=exc)
    return Response(
        _build_error_payload(
            "INTERNAL_SERVER_ERROR",
            "An unexpected internal error occurred.",
            {},
        ),
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
