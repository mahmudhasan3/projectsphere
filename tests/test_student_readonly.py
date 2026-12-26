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

SUPERVISOR_FIELDS = {"id", "name", "email", "department",
                     "research_areas", "capacity", "current_load"}
THESIS_FIELDS = {"id", "group_id", "category", "manuscript_url",
                 "status", "feedback", "is_published"}


def skip_if_empty(items, what):
    if not items:
        pytest.skip(f"No {what} in the live database, cannot verify items")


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


# ---------- SUPERVISOR LIST ----------

def test_supervisor_list_returns_json_list(base_url, auth_headers):
    r = requests.get(f"{base_url}/supervisors",
                     headers=auth_headers, timeout=TIMEOUT)
    assert r.status_code == 200
    assert "application/json" in r.headers["content-type"]
    assert isinstance(r.json(), list)


def test_supervisor_items_have_expected_fields(base_url, auth_headers):
    r = requests.get(f"{base_url}/supervisors",
                     headers=auth_headers, timeout=TIMEOUT)
    skip_if_empty(r.json(), "supervisors")
    for item in r.json():
        assert SUPERVISOR_FIELDS <= set(item.keys())


def test_supervisor_capacity_values_are_not_negative(base_url, auth_headers):
    r = requests.get(f"{base_url}/supervisors",
                     headers=auth_headers, timeout=TIMEOUT)
    skip_if_empty(r.json(), "supervisors")
    for item in r.json():
        assert item["capacity"] >= 0
        assert item["current_load"] >= 0


def test_supervisor_list_does_not_expose_password(base_url, auth_headers):
    r = requests.get(f"{base_url}/supervisors",
                     headers=auth_headers, timeout=TIMEOUT)
    skip_if_empty(r.json(), "supervisors")
    assert "password" not in r.text.lower()


def test_supervisor_filter_with_unknown_area(base_url, auth_headers):
    r = requests.get(f"{base_url}/supervisors",
                     params={"area": "NoSuchResearchArea12345"},
                     headers=auth_headers, timeout=TIMEOUT)
    assert r.status_code == 200
    assert r.json() == []


# ---------- THESIS / PROJECT REPOSITORY ----------

@pytest.mark.parametrize("path", ["/theses/repository",
                                  "/projects/repository"])
def test_repository_returns_list(base_url, auth_headers, path):
    r = requests.get(f"{base_url}{path}",
                     headers=auth_headers, timeout=TIMEOUT)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


@pytest.mark.parametrize("path", ["/theses/repository",
                                  "/projects/repository"])
def test_repository_items_have_expected_fields(base_url, auth_headers, path):
    r = requests.get(f"{base_url}{path}",
                     headers=auth_headers, timeout=TIMEOUT)
    skip_if_empty(r.json(), "published work")
    for item in r.json():
        assert THESIS_FIELDS <= set(item.keys())


@pytest.mark.parametrize("path", ["/theses/repository",
                                  "/projects/repository"])
def test_repository_shows_only_published_work(base_url, auth_headers, path):
    r = requests.get(f"{base_url}{path}",
                     headers=auth_headers, timeout=TIMEOUT)
    skip_if_empty(r.json(), "published work")
    for item in r.json():
        assert item["is_published"] is True


def test_thesis_and_project_repositories_do_not_overlap(
        base_url, auth_headers):
    theses = requests.get(f"{base_url}/theses/repository",
                          headers=auth_headers, timeout=TIMEOUT).json()
    projects = requests.get(f"{base_url}/projects/repository",
                            headers=auth_headers, timeout=TIMEOUT).json()
    skip_if_empty(theses + projects, "published work")
    assert {t["id"] for t in theses}.isdisjoint({p["id"] for p in projects})


# ---------- MY PROPOSAL / THESIS ----------

def test_my_proposal_endpoint_for_student(base_url, auth_headers):
    r = requests.get(f"{base_url}/proposals/mine",
                     headers=auth_headers, timeout=TIMEOUT)
    # 200 if a proposal exists, 404 if not; never 401/403/500
    assert r.status_code in (200, 404)


def test_proposal_history_returns_list(base_url, auth_headers):
    r = requests.get(f"{base_url}/proposals/history",
                     headers=auth_headers, timeout=TIMEOUT)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_my_thesis_endpoint_for_student(base_url, auth_headers):
    r = requests.get(f"{base_url}/theses/mine",
                     headers=auth_headers, timeout=TIMEOUT)
    assert r.status_code in (200, 404)


# ---------- ACCESS TO OTHER GROUPS' DATA ----------

OTHER_GROUP_ENDPOINTS = [
    "/groups/999999/tasks",
    "/groups/999999/progress",
    "/groups/999999/messages",
    "/tasks/999999/submissions",
]


@pytest.mark.parametrize("path", OTHER_GROUP_ENDPOINTS)
def test_cannot_read_data_of_nonexistent_or_other_group(
        base_url, auth_headers, path):
    r = requests.get(f"{base_url}{path}",
                     headers=auth_headers, timeout=TIMEOUT)
    assert r.status_code in (403, 404)


@pytest.mark.parametrize("path", OTHER_GROUP_ENDPOINTS)
def test_group_data_requires_login(base_url, path):
    r = requests.get(f"{base_url}{path}", timeout=TIMEOUT)
    assert r.status_code == 401


def test_invalid_group_id_format_returns_validation_error(
        base_url, auth_headers):
    r = requests.get(f"{base_url}/groups/not-a-number/tasks",
                     headers=auth_headers, timeout=TIMEOUT)
    assert r.status_code == 422


# ---------- ERROR HANDLING ----------

def test_error_response_does_not_leak_stack_trace(base_url, auth_headers):
    r = requests.get(f"{base_url}/groups/999999/tasks",
                     headers=auth_headers, timeout=TIMEOUT)
    assert "traceback" not in r.text.lower()
    assert "sqlalchemy" not in r.text.lower()