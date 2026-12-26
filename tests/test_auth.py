import pytest
import requests

TIMEOUT = 30

VALID_REGISTER = {
    "name": "Test User",
    "email": "test.user@niter.edu.bd",
    "password": "StrongPass@123",
    "student_id": "CS-0000000",
    "department": "CSE",
    "level": "4",
    "term": "1",
    "section": "A",
}


# ---------- LOGIN ----------

def test_login_empty_body(base_url):
    r = requests.post(f"{base_url}/auth/login", json={}, timeout=TIMEOUT)
    assert r.status_code == 422


def test_login_missing_password(base_url):
    r = requests.post(f"{base_url}/auth/login",
                      json={"email": "a@niter.edu.bd"}, timeout=TIMEOUT)
    assert r.status_code == 422


def test_login_invalid_email_format(base_url):
    r = requests.post(f"{base_url}/auth/login",
                      json={"email": "not-an-email", "password": "x"},
                      timeout=TIMEOUT)
    assert r.status_code == 422


def test_login_unknown_user_rejected(base_url):
    r = requests.post(f"{base_url}/auth/login",
                      json={"email": "nobody.here@niter.edu.bd",
                            "password": "WrongPass@123"},
                      timeout=TIMEOUT)
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid email or password"
    assert "access_token" not in r.text


def test_login_sql_injection_string_rejected(base_url):
    r = requests.post(f"{base_url}/auth/login",
                      json={"email": "nobody.here@niter.edu.bd",
                            "password": "' OR '1'='1"},
                      timeout=TIMEOUT)
    assert r.status_code == 401
    assert "access_token" not in r.text


# ---------- REGISTER ----------

def test_register_empty_body(base_url):
    r = requests.post(f"{base_url}/auth/register", json={}, timeout=TIMEOUT)
    assert r.status_code == 422


@pytest.mark.parametrize("missing_field", list(VALID_REGISTER.keys()))
def test_register_missing_required_field(base_url, missing_field):
    data = {k: v for k, v in VALID_REGISTER.items() if k != missing_field}
    r = requests.post(f"{base_url}/auth/register", json=data, timeout=TIMEOUT)
    assert r.status_code == 422


def test_register_invalid_email_format(base_url):
    data = {**VALID_REGISTER, "email": "not-an-email"}
    r = requests.post(f"{base_url}/auth/register", json=data, timeout=TIMEOUT)
    assert r.status_code == 422


def test_register_non_university_email_rejected(base_url):
    data = {**VALID_REGISTER, "email": "someone@example.com"}
    r = requests.post(f"{base_url}/auth/register", json=data, timeout=TIMEOUT)
    assert r.status_code == 400
    assert "niter.edu.bd" in r.json()["detail"]


# ---------- EMAIL VERIFICATION ----------

def test_verify_email_missing_code(base_url):
    r = requests.post(f"{base_url}/auth/verify-email",
                      json={"email": "a@niter.edu.bd"}, timeout=TIMEOUT)
    assert r.status_code == 422


def test_verify_email_wrong_code_rejected(base_url):
    r = requests.post(f"{base_url}/auth/verify-email",
                      json={"email": "nobody.here@niter.edu.bd",
                            "code": "000000"},
                      timeout=TIMEOUT)
    assert r.status_code == 404


def test_resend_verification_invalid_email(base_url):
    r = requests.post(f"{base_url}/auth/resend-verification",
                      json={"email": "bad-email"}, timeout=TIMEOUT)
    assert r.status_code == 422


# ---------- PASSWORD RESET ----------

def test_forgot_password_invalid_email(base_url):
    r = requests.post(f"{base_url}/auth/forgot-password",
                      json={"email": "bad-email"}, timeout=TIMEOUT)
    assert r.status_code == 422


def test_forgot_password_unknown_email_no_server_error(base_url):
    r = requests.post(f"{base_url}/auth/forgot-password",
                      json={"email": "nobody.here@niter.edu.bd"},
                      timeout=TIMEOUT)
    assert r.status_code == 200
    assert "If that email is registered" in r.json()["message"]


def test_reset_password_missing_fields(base_url):
    r = requests.post(f"{base_url}/auth/reset-password",
                      json={}, timeout=TIMEOUT)
    assert r.status_code == 422


def test_reset_password_invalid_token_rejected(base_url):
    r = requests.post(f"{base_url}/auth/reset-password",
                      json={"token": "invalid-token",
                            "new_password": "NewPass@12345"},
                      timeout=TIMEOUT)
    assert r.status_code == 400


def test_set_password_invalid_token_rejected(base_url):
    r = requests.post(f"{base_url}/auth/set-password",
                      json={"token": "invalid-token",
                            "password": "NewPass@12345"},
                      timeout=TIMEOUT)
    assert r.status_code == 400


# ---------- AUTHORIZATION (JWT) ----------

PROTECTED_ENDPOINTS = [
    "/settings/profile",
    "/groups/me",
    "/proposals/mine",
    "/theses/mine",
    "/supervisors/me/groups",
    "/admin/students",
    "/admin/groups",
]


@pytest.mark.parametrize("path", PROTECTED_ENDPOINTS)
def test_protected_endpoint_without_token(base_url, path):
    r = requests.get(f"{base_url}{path}", timeout=TIMEOUT)
    assert r.status_code == 401


@pytest.mark.parametrize("path", PROTECTED_ENDPOINTS)
def test_protected_endpoint_with_invalid_token(base_url, path):
    r = requests.get(f"{base_url}{path}",
                     headers={"Authorization": "Bearer invalid.token.value"},
                     timeout=TIMEOUT)
    assert r.status_code == 401