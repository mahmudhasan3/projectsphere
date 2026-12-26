import os
import pytest
import requests

TIMEOUT = 30
EMAIL = os.getenv("TEST_EMAIL")
PASSWORD = os.getenv("TEST_PASSWORD")

pytestmark = pytest.mark.skipif(
    not (EMAIL and PASSWORD),
    reason="TEST_EMAIL and TEST_PASSWORD environment variables are not set",
)


@pytest.fixture(scope="module")
def token(base_url):
    r = requests.post(f"{base_url}/auth/login",
                      json={"email": EMAIL, "password": PASSWORD},
                      timeout=TIMEOUT)
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture
def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


# ---------- SUCCESSFUL LOGIN ----------

def test_login_success_returns_token(base_url):
    r = requests.post(f"{base_url}/auth/login",
                      json={"email": EMAIL, "password": PASSWORD},
                      timeout=TIMEOUT)
    assert r.status_code == 200
    body = r.json()
    assert body["access_token"]
    assert body["token_type"].lower() == "bearer"


def test_login_wrong_password_for_existing_account(base_url):
    r = requests.post(f"{base_url}/auth/login",
                      json={"email": EMAIL, "password": "WrongPass@999"},
                      timeout=TIMEOUT)
    assert r.status_code == 401
    assert "access_token" not in r.text


# ---------- PROFILE (AUTHENTICATED) ----------

def test_profile_returns_own_data(base_url, auth_headers):
    r = requests.get(f"{base_url}/settings/profile",
                     headers=auth_headers, timeout=TIMEOUT)
    assert r.status_code == 200
    body = r.json()
    assert body["email"].lower() == EMAIL.lower()
    assert body["role"].lower() == "student"


def test_profile_has_expected_fields(base_url, auth_headers):
    r = requests.get(f"{base_url}/settings/profile",
                     headers=auth_headers, timeout=TIMEOUT)
    assert {"id", "name", "email", "role", "photo_url",
            "theme_preference"} <= set(r.json().keys())


def test_profile_does_not_expose_password(base_url, auth_headers):
    r = requests.get(f"{base_url}/settings/profile",
                     headers=auth_headers, timeout=TIMEOUT)
    assert "password" not in r.text.lower()


def test_my_group_endpoint_works_for_student(base_url, auth_headers):
    r = requests.get(f"{base_url}/groups/me",
                     headers=auth_headers, timeout=TIMEOUT)
    # 200 if the student has a group, 404 if not; never 401/403/500
    assert r.status_code in (200, 404)


# ---------- ROLE-BASED AUTHORIZATION ----------

FORBIDDEN_FOR_STUDENT = [
    "/admin/students",
    "/admin/groups",
    "/admin/supervisors",
    "/admin/semesters",
    "/supervisors/me/groups",
    "/proposals/pending-review",
    "/theses/pending-review",
]


@pytest.mark.parametrize("path", FORBIDDEN_FOR_STUDENT)
def test_student_cannot_access_admin_or_supervisor_endpoints(
        base_url, auth_headers, path):
    r = requests.get(f"{base_url}{path}",
                     headers=auth_headers, timeout=TIMEOUT)
    assert r.status_code == 403


# ---------- JWT TAMPERING ----------

def test_tampered_token_rejected(base_url, token):
    bad = token[:-3] + ("abc" if not token.endswith("abc") else "xyz")
    r = requests.get(f"{base_url}/settings/profile",
                     headers={"Authorization": f"Bearer {bad}"},
                     timeout=TIMEOUT)
    assert r.status_code == 401