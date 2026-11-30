"""Standard API response helpers."""

from rest_framework.response import Response
from rest_framework import status


def success(data=None, message: str = "Success", status_code: int = 200) -> Response:
    return Response(
        {"success": True, "message": message, "data": data},
        status=status_code,
    )


def created(data=None, message: str = "Created") -> Response:
    return success(data=data, message=message, status_code=status.HTTP_201_CREATED)


def error(message: str = "Error", status_code: int = 400, errors=None) -> Response:
    body = {"success": False, "message": message}
    if errors is not None:
        body["errors"] = errors
    return Response(body, status=status_code)


def not_found(message: str = "Resource not found") -> Response:
    return error(message=message, status_code=status.HTTP_404_NOT_FOUND)


def forbidden(message: str = "Permission denied") -> Response:
    return error(message=message, status_code=status.HTTP_403_FORBIDDEN)
