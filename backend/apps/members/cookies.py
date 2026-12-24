# apps/members/cookies.py

import hashlib
import hmac
import secrets

from django.conf import settings


def _generate_csrf_token(refresh: str | None = None) -> str:
    """Generate a high-entropy double-submit CSRF token cryptographically bound via HMAC to
    the session's refresh token when available (mitigates subdomain cookie tossing — SEC-M01)."""
    nonce = secrets.token_urlsafe(24)
    if not refresh:
        return secrets.token_urlsafe(32)
    sig = hmac.new(
        settings.SECRET_KEY.encode(),
        f"{nonce}:{refresh[-24:]}".encode(),
        hashlib.sha256,
    ).hexdigest()[:24]
    return f"{nonce}.{sig}"


def set_auth_cookies(response, access: str, refresh: str | None = None):
    response.set_cookie(
        settings.AUTH_COOKIE_ACCESS, access,
        max_age=int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()),
        httponly=True, secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE, path="/",
    )
    if refresh is not None:
        response.set_cookie(
            settings.AUTH_COOKIE_REFRESH, refresh,
            max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
            httponly=True, secure=settings.AUTH_COOKIE_SECURE,
            samesite=settings.AUTH_COOKIE_SAMESITE, path=settings.AUTH_REFRESH_COOKIE_PATH,
        )
    csrf_value = _generate_csrf_token(refresh)
    response.set_cookie(
        settings.AUTH_COOKIE_CSRF, csrf_value,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=False, secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE, path="/",
    )


def clear_auth_cookies(response):
    samesite = settings.AUTH_COOKIE_SAMESITE
    response.delete_cookie(settings.AUTH_COOKIE_ACCESS, path="/", samesite=samesite)
    response.delete_cookie(
        settings.AUTH_COOKIE_REFRESH, path=settings.AUTH_REFRESH_COOKIE_PATH, samesite=samesite
    )
    response.delete_cookie(settings.AUTH_COOKIE_CSRF, path="/", samesite=samesite)
