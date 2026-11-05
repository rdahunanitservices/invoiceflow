from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from core import views as core_views
from core.throttling import (
    LoginAccountThrottle,
    LoginIPThrottle,
    PasswordResetThrottle,
    throttle_post,
)

sign_in_limits = throttle_post(LoginIPThrottle, LoginAccountThrottle)

urlpatterns = [
    # Rate-limited versions of the sign-in and reset views; listed before the
    # stock URLs so they match first.
    path("admin/login/", sign_in_limits(admin.site.login)),
    path("accounts/login/", sign_in_limits(auth_views.LoginView.as_view()), name="login"),
    path(
        "accounts/password_reset/",
        throttle_post(PasswordResetThrottle)(auth_views.PasswordResetView.as_view()),
        name="password_reset",
    ),
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("api/", include("billing.api_urls")),
    path("demo/", include("demo.urls")),
    path("healthz", core_views.healthz, name="healthz"),
    path("", include("billing.urls")),
]
