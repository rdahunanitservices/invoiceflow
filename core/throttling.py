"""Rate limits for sign-in, password reset, and the demo button.

These reuse DRF's throttles so the HTML views and the API count the same way.
Counters live in the default cache, which settings point at the database:
serverless instances don't share memory, so a per-process cache would let an
attacker spread guesses across instances.
"""

import hashlib
from functools import wraps

from django.shortcuts import render
from rest_framework.throttling import SimpleRateThrottle


class _PerIPThrottle(SimpleRateThrottle):
    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LoginIPThrottle(_PerIPThrottle):
    """Sign-in attempts from one address."""

    scope = "login"


class LoginAccountThrottle(SimpleRateThrottle):
    """Sign-in attempts against one username, from any address."""

    scope = "login_account"

    def get_cache_key(self, request, view):
        data = getattr(request, "data", None) or request.POST
        username = str(data.get("username", "")).strip().lower()
        if not username:
            return None
        digest = hashlib.sha256(username.encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}


class PasswordResetThrottle(_PerIPThrottle):
    """Password-reset emails requested from one address."""

    scope = "password_reset"


class DemoStartThrottle(_PerIPThrottle):
    """Demo workspaces opened from one address, so one visitor can't use up the
    hourly demo allowance for everyone."""

    scope = "demo"


def throttle_post(*throttle_classes):
    """Apply throttles to POSTs on a plain Django view; answer 429 when exceeded."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method == "POST":
                for throttle_class in throttle_classes:
                    throttle = throttle_class()
                    if not throttle.allow_request(request, view):
                        return too_many_requests(request, throttle.wait())
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def too_many_requests(request, wait):
    response = render(request, "429.html", {"wait_minutes": _minutes(wait)}, status=429)
    if wait:
        response["Retry-After"] = str(int(wait) + 1)
    return response


def _minutes(wait):
    return max(1, round((wait or 60) / 60))
