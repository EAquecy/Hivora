from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.views import exception_handler as drf_handler


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"

    def __init__(self, detail, **extra):
        super().__init__(detail)
        self.extra = extra


class Forbidden(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "forbidden"


def exception_handler(exc, context):
    """One error shape: {"error": "sentence", "fields": {...}, ...extra}."""
    if isinstance(exc, DjangoValidationError):
        exc = ValidationError(exc.messages)
    response = drf_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, ValidationError):
        response.status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
        detail = exc.detail
        fields = detail if isinstance(detail, dict) else {}
        response.data = {"error": first_message(detail), "fields": {k: first_message(v) for k, v in fields.items()}}
    else:
        response.data = {"error": str(response.data.get("detail", "Something went wrong.")), **getattr(exc, "extra", {})}
    return response


def first_message(detail):
    while isinstance(detail, (list, dict)) and detail:
        detail = next(iter(detail.values())) if isinstance(detail, dict) else detail[0]
    return str(detail)
