# apps/members/authentication.py

import hmac

from django.conf import settings
from django.utils.translation import gettext as _
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken

from .language import activate_member_language

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def issue_member_refresh_token(member) -> RefreshToken:
    """Issue a SimpleJWT RefreshToken bound to `member.token_version` so deactivations or
    security revocations invalidate both access and refresh tokens immediately (SEC-H01)."""
    refresh = RefreshToken.for_user(member)
    refresh["tv"] = getattr(member, "token_version", 1)
    return refresh


def verify_cookie_csrf(request):
    """Double-submit CSRF check for cookie-authenticated unsafe requests (including refresh and logout)."""
    sent = request.headers.get("X-CSRF-Token")
    cookie_csrf = request.COOKIES.get(settings.AUTH_COOKIE_CSRF)
    if not sent or not cookie_csrf or not hmac.compare_digest(sent, cookie_csrf):
        raise PermissionDenied(_("CSRF check failed."))


class CookieJWTAuthentication(JWTAuthentication):
    """
    Reads the access token from an Authorization header if present (mobile /
    explicit bearer clients — no CSRF risk, browsers don't auto-attach custom
    headers cross-site). Otherwise falls back to the httpOnly access-token
    cookie (web). When the cookie path is used, unsafe methods must also
    carry a matching X-CSRF-Token header (double-submit), since the cookie
    itself is sent automatically by the browser and cannot alone prove the
    request came from our own frontend.
    """

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        token_tv = validated_token.get("tv")
        current_tv = getattr(user, "token_version", 1)
        if token_tv is not None and int(token_tv) != int(current_tv):
            raise AuthenticationFailed(_("Token has been revoked."), code="token_revoked")
        return user

    def authenticate(self, request):
        result = self._authenticate(request)
        if result is not None:
            activate_member_language(request, result[0])  # the member's language wins over the browser's
        return result

    def _authenticate(self, request):
        header = self.get_header(request)
        if header is not None:
            raw_token = self.get_raw_token(header)
            if raw_token is None:
                return None
            validated = self.get_validated_token(raw_token)
            return self.get_user(validated), validated

        raw_token = request.COOKIES.get(settings.AUTH_COOKIE_ACCESS)
        if raw_token is None:
            return None

        validated = self.get_validated_token(raw_token)

        if request.method not in SAFE_METHODS:
            verify_cookie_csrf(request)

        return self.get_user(validated), validated
