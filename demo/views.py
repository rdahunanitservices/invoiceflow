from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from core.throttling import DemoStartThrottle

from . import services


@require_POST
def start(request):
    """Create a private sample workspace and sign the visitor straight into it."""
    if not DemoStartThrottle().allow_request(request, None):
        messages.error(request, "You've opened several demos already. Please try again later.")
        return redirect("login")
    try:
        user = services.create_workspace()
    except services.DemoBusy:
        messages.error(request, "The demo is busy right now. Please try again in a few minutes.")
        return redirect("login")
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session.set_expiry(services.DEMO_LIFETIME)
    return redirect("billing:dashboard")
