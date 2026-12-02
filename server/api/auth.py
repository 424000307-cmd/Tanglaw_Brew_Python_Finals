"""API plumbing: error type, authentication helpers and the @api_view decorator.

Authentication rules
  * Token  -> `Authorization: Token <key>` header. Works for every method.
  * Session -> a logged-in browser session is accepted for READ-ONLY (GET) calls only.
    Writes need a token, because token headers (unlike cookies) are not vulnerable
    to CSRF attacks.
"""
import json
from functools import wraps

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from accounts.models import ApiToken

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


class ApiError(Exception):
    """Raise inside an API view to return a JSON error with the given HTTP status."""

    def __init__(self, status, message, details=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details


def error_response(status, message, details=None):
    body = {"error": message}
    if details:
        body["details"] = details
    return JsonResponse(body, status=status)


def authenticate(request):
    """Return the User making this request, or None."""
    header = request.headers.get("Authorization", "")
    if header:
        parts = header.split()
        if len(parts) != 2 or parts[0].lower() != "token":
            raise ApiError(401, "Malformed Authorization header. Use: Token <key>")
        try:
            return ApiToken.objects.select_related("user").get(key=parts[1], user__is_active=True).user
        except ApiToken.DoesNotExist:
            raise ApiError(401, "Invalid or expired token.")

    if request.method in SAFE_METHODS and request.user.is_authenticated:
        return request.user
    return None


def require_login(request):
    user = authenticate(request)
    if user is None:
        raise ApiError(401, "Authentication required.")
    return user


def require_staff(request):
    user = require_login(request)
    if not user.is_staff:
        raise ApiError(403, "Staff access required.")
    return user


def api_view(methods):
    """Decorator: restrict HTTP methods, parse JSON bodies, and turn ApiError /
    unexpected exceptions into clean JSON responses."""

    def decorator(view):
        @csrf_exempt  # safe: writes require a token header, never a cookie
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method not in methods:
                response = error_response(405, f"Method {request.method} not allowed.")
                response["Allow"] = ", ".join(methods)
                return response

            request.json = {}
            if request.method in ("POST", "PATCH", "PUT") and request.body:
                try:
                    request.json = json.loads(request.body)
                except json.JSONDecodeError:
                    return error_response(400, "Request body must be valid JSON.")
                if not isinstance(request.json, dict):
                    return error_response(400, "JSON body must be an object.")

            try:
                return view(request, *args, **kwargs)
            except ApiError as error:
                return error_response(error.status, error.message, error.details)
            except Exception:  # last-resort safety net
                import logging

                logging.getLogger(__name__).exception("Unhandled API error")
                return error_response(500, "Internal server error.")

        return wrapper

    return decorator
