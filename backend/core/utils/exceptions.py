"""Custom DRF exception handler."""

import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        return Response(
            {
                "error": True,
                "message": _flatten_errors(response.data),
                "status_code": response.status_code,
            },
            status=response.status_code,
        )

    # Unhandled exception
    logger.exception("Unhandled exception in view: %s", exc)
    return Response(
        {"error": True, "message": "An internal server error occurred.", "status_code": 500},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def _flatten_errors(data) -> str:
    if isinstance(data, dict):
        messages = []
        for key, val in data.items():
            if isinstance(val, list):
                messages.append(f"{key}: {', '.join(str(v) for v in val)}")
            else:
                messages.append(str(val))
        return " | ".join(messages)
    if isinstance(data, list):
        return " | ".join(str(item) for item in data)
    return str(data)
