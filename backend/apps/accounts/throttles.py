"""Rate-limiting throttles for public authentication endpoints."""

from rest_framework.throttling import AnonRateThrottle


class LoginRateThrottle(AnonRateThrottle):
    """Limits repeated login attempts per IP."""

    scope = "auth_login"


class RegisterRateThrottle(AnonRateThrottle):
    """Limits repeated registration attempts per IP."""

    scope = "auth_register"
