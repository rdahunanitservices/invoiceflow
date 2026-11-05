import pytest
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Organization, User


@pytest.fixture(autouse=True)
def reset_throttles(db):
    cache.clear()


def _sign_in(client, username="alex", password=None, ip="203.0.113.7", url=None):
    return client.post(
        url or reverse("login"),
        {"username": username, "password": password or "wrong"},
        REMOTE_ADDR=ip,
    )


def test_sign_in_still_works(client, user):
    response = _sign_in(client, password="correct-horse-battery")
    assert response.status_code == 302


def test_sign_in_is_limited_per_address(client, user):
    codes = [_sign_in(client).status_code for _ in range(11)]

    assert codes[:10] == [200] * 10  # the form re-renders with an error
    assert codes[10] == 429
    # Even the right password is refused until the window passes.
    assert _sign_in(client, password="correct-horse-battery").status_code == 429


def test_sign_in_is_limited_per_username_across_addresses(client, user):
    codes = [_sign_in(client, ip=f"198.51.100.{n}").status_code for n in range(31)]

    assert codes[:30] == [200] * 30
    assert codes[30] == 429
    # Another account isn't affected.
    assert _sign_in(client, username="sam", ip="198.51.100.200").status_code == 200


def test_throttled_response_says_when_to_retry(client, user):
    for _ in range(10):
        _sign_in(client)
    response = _sign_in(client)

    assert response.status_code == 429
    assert int(response["Retry-After"]) > 0
    assert "Too many attempts" in response.content.decode()


def test_admin_sign_in_is_limited(client, db):
    User.objects.create_superuser("boss", password="correct-horse-battery")
    url = reverse("admin:login")
    codes = [_sign_in(client, username="boss", url=url).status_code for _ in range(11)]

    assert codes[:10] == [200] * 10
    assert codes[10] == 429


def test_sign_in_page_itself_is_never_throttled(client, user):
    for _ in range(10):
        _sign_in(client)
    _sign_in(client)
    assert client.get(reverse("login"), REMOTE_ADDR="203.0.113.7").status_code == 200


def test_password_reset_requests_are_limited(client, db):
    url = reverse("password_reset")
    codes = [
        client.post(url, {"email": "nobody@example.com"}, REMOTE_ADDR="203.0.113.9").status_code
        for _ in range(6)
    ]

    assert codes[:5] == [302] * 5
    assert codes[5] == 429


def test_demo_button_is_limited_per_address(client, db):
    for _ in range(5):
        client.post(reverse("demo:start"), REMOTE_ADDR="203.0.113.5")
        client.logout()

    response = client.post(reverse("demo:start"), REMOTE_ADDR="203.0.113.5", follow=True)

    assert "opened several demos already" in response.content.decode()
    assert Organization.objects.filter(is_demo=True).count() == 5
    # A different visitor can still open one.
    client.post(reverse("demo:start"), REMOTE_ADDR="203.0.113.6")
    assert Organization.objects.filter(is_demo=True).count() == 6


def test_api_token_is_limited_per_username_across_addresses(user):
    api = APIClient()
    codes = [
        api.post(
            "/api/auth/token/",
            {"username": "alex", "password": "wrong"},
            REMOTE_ADDR=f"198.51.100.{n}",
        ).status_code
        for n in range(31)
    ]

    assert codes[:30] == [400] * 30
    assert codes[30] == 429
