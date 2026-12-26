"""
ProjectSphere - FRONTEND tests for the ADMIN role (Selenium + pytest).

Credentials come from environment variables, never from the code:

    $env:ADMIN_EMAIL="admin-email"
    $env:ADMIN_PASSWORD="admin-password"
    python -m pytest tests/test_admin_ui.py -v

Tests are skipped automatically when the variables are not set.
Every test is read-only: nothing is created, imported, deactivated, locked
or published (buttons such as "+ Add supervisor" or "Import students" are
checked for presence, never clicked).
Set HEADLESS=1 to run without opening a visible browser window.
"""
import os
import re
import time
import pytest
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

URL = "https://projectsphere-frontend.vercel.app/"
API_URL = os.getenv("API_BASE_URL", "https://projectsphere-39m1.onrender.com")
EMAIL = os.getenv("ADMIN_EMAIL")
PASSWORD = os.getenv("ADMIN_PASSWORD")
WAIT = 45

DASHBOARD_READY = "Manage people, groups, semesters, and thesis publication."


# ---------------------------------------------------------------- helpers

def body_text(driver):
    return driver.find_element(By.TAG_NAME, "body").text


def wait_for_text(driver, text, timeout=WAIT):
    WebDriverWait(driver, timeout).until(lambda d: text in body_text(d))


def wait_until_text_gone(driver, text, timeout=20):
    WebDriverWait(driver, timeout).until(lambda d: text not in body_text(d))


def visible_clickables(driver, label):
    xpath = (f"//*[self::a or self::button]"
             f"[normalize-space(.)='{label}']")
    return [e for e in driver.find_elements(By.XPATH, xpath)
            if e.is_displayed()]


def has_button(driver, label):
    xpath = (f"//*[self::a or self::button]"
             f"[contains(normalize-space(.), '{label}')]")
    return any(e.is_displayed() for e in driver.find_elements(By.XPATH, xpath))


def click_nav(driver, label):
    WebDriverWait(driver, 15).until(
        lambda d: len(visible_clickables(d, label)) > 0)
    visible_clickables(driver, label)[0].click()


def close_menu(driver):
    driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)


def open_profile_menu(driver):
    """The avatar is a round button showing initials (or a photo)."""
    if "Sign out" in body_text(driver):      # menu is already open
        return
    xpath = ("//header//*[self::a or self::button] | "
             "//nav//*[self::a or self::button]")
    for _ in range(3):
        avatar = None
        for el in driver.find_elements(By.XPATH, xpath):
            label = el.text.strip()
            if el.is_displayed() and 0 < len(label) <= 3 and label.isupper():
                avatar = el
        if avatar is None:
            photos = [e for e in driver.find_elements(
                By.XPATH, "//button[.//img]") if e.is_displayed()]
            avatar = photos[-1]
        avatar.click()
        try:
            wait_for_text(driver, "Sign out", timeout=5)
            return
        except Exception:
            continue          # click was lost (page re-rendered): try again
    wait_for_text(driver, "Sign out", timeout=5)


def make_driver():
    options = webdriver.ChromeOptions()
    if os.getenv("HEADLESS") == "1":
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1400,900")
    return webdriver.Chrome(options=options)


def require_credentials():
    if not (EMAIL and PASSWORD):
        pytest.skip("ADMIN_EMAIL and ADMIN_PASSWORD are not set")


def fresh_login_page(driver):
    driver.get(URL)
    driver.execute_script("window.localStorage.clear();"
                          "window.sessionStorage.clear();")
    driver.delete_all_cookies()
    driver.get(URL)
    WebDriverWait(driver, WAIT).until(
        lambda d: d.find_elements(By.ID, "login-email"))


def login_with(driver, email, password):
    driver.find_element(By.ID, "login-email").send_keys(email)
    driver.find_element(By.ID, "login-password").send_keys(password)
    driver.find_element(
        By.XPATH, "//button[@type='submit' and contains(., 'Sign in')]"
    ).click()


def click_close(driver):
    driver.find_element(
        By.XPATH, "//button[contains(., 'Close')]").click()


def api_get(path):
    """Fetches the data the screen is expected to show (read-only)."""
    login = requests.post(f"{API_URL}/auth/login",
                          json={"email": EMAIL, "password": PASSWORD},
                          timeout=90)
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    return requests.get(f"{API_URL}{path}", headers=headers, timeout=60).json()


def open_page(driver, menu_label, ready_text):
    click_nav(driver, menu_label)
    wait_for_text(driver, ready_text)
    wait_until_text_gone(driver, "Loading", timeout=40)   # data has arrived
    return driver


# --------------------------------------------------------------- fixtures

@pytest.fixture(scope="module", autouse=True)
def wake_backend():
    """The free Render server sleeps when idle; wake it before the tests."""
    try:
        requests.get(API_URL + "/", timeout=120)
    except Exception:
        pass


@pytest.fixture(scope="module")
def browser():
    require_credentials()
    driver = make_driver()
    yield driver
    driver.quit()


@pytest.fixture
def page(browser):
    fresh_login_page(browser)
    return browser


@pytest.fixture(scope="module")
def logged_in():
    require_credentials()
    driver = make_driver()
    fresh_login_page(driver)
    login_with(driver, EMAIL, PASSWORD)
    wait_for_text(driver, "Signed in successfully")
    click_close(driver)
    wait_for_text(driver, DASHBOARD_READY)
    yield driver
    driver.quit()


@pytest.fixture
def dash(logged_in):
    click_nav(logged_in, "Overview")
    wait_for_text(logged_in, DASHBOARD_READY)
    return logged_in


@pytest.fixture(scope="module")
def supervisors():
    require_credentials()
    return api_get("/admin/supervisors")


@pytest.fixture(scope="module")
def students():
    require_credentials()
    return api_get("/admin/students")


@pytest.fixture(scope="module")
def groups():
    require_credentials()
    return api_get("/admin/groups")


@pytest.fixture(scope="module")
def semesters():
    require_credentials()
    return api_get("/admin/semesters")


# ================================================================
# 1. LOGIN
# ================================================================

def test_login_shows_welcome_with_admin_role(page):
    login_with(page, EMAIL, PASSWORD)
    wait_for_text(page, "Signed in successfully")
    text = body_text(page)
    assert "Welcome back," in text
    assert "Admin" in text
    assert has_button(page, "Close")


def test_wrong_password_shows_error(page):
    login_with(page, EMAIL, "WrongPass@999")
    wait_for_text(page, "Invalid email or password")
    assert "Signed in successfully" not in body_text(page)


def test_close_button_opens_the_admin_portal(page):
    login_with(page, EMAIL, PASSWORD)
    wait_for_text(page, "Signed in successfully")
    click_close(page)
    wait_for_text(page, DASHBOARD_READY)
    assert "Sign in to manage your capstone and thesis" not in body_text(page)


# ================================================================
# 2. OVERVIEW (dashboard)
# ================================================================

@pytest.mark.parametrize("label", ["Overview", "Supervisors", "Students",
                                   "Groups", "Semesters", "Approval"])
def test_main_menu_item_is_present(dash, label):
    assert len(visible_clickables(dash, label)) > 0


def test_overview_sections_are_present(dash):
    text = body_text(dash)
    for expected in ["ADMIN PORTAL", "System overview", DASHBOARD_READY,
                     "ADMINISTRATIVE WORKFLOW", "1. Add supervisors",
                     "2. Import students", "3. Assign groups",
                     "4. Activate semester"]:
        assert expected in text


def test_admin_overview_hides_student_and_supervisor_content(dash):
    text = body_text(dash)
    assert "Your project journey" not in text
    assert "SUPERVISOR PORTAL" not in text


@pytest.mark.parametrize("label,path,next_line", [
    ("Supervisors", "/admin/supervisors", "Manage capacity and invitations"),
    ("Students", "/admin/students", "Import and manage student accounts"),
    ("Groups", "/admin/groups", "Assign supervisors and resolve conflicts"),
    ("Semesters", "/admin/semesters", "Control deadlines and active semester"),
])
def test_overview_counts_match_backend(dash, label, path, next_line):
    expected = len(api_get(path))
    assert re.search(rf"{label}\s+{expected}\s+{next_line}", body_text(dash))


# ================================================================
# 3. MANAGEMENT PAGES (read-only)
# ================================================================

def test_supervisors_page_matches_backend(dash, supervisors):
    open_page(dash, "Supervisors", "Supervisor Management")
    text = body_text(dash)
    assert "Add supervisors, monitor capacity, and manage invitations." in text
    assert has_button(dash, "Add supervisor")       # presence only
    assert f"All supervisors ({len(supervisors)})" in text
    for item in supervisors:
        assert item["name"].lower() in text.lower()
        assert item["email"] in text


def test_students_page_matches_backend(dash, students):
    open_page(dash, "Students", "Student Management")
    text = body_text(dash)
    for expected in ["Import a student CSV", "Required CSV columns",
                     "name, email, student_id, department, level, term, section"]:
        assert expected in text
    assert has_button(dash, "Import students")      # presence only
    assert f"All students ({len(students)})" in text
    for item in students:
        assert item["name"] in text
        assert item["email"] in text


def test_students_page_has_search_box(dash):
    open_page(dash, "Students", "Student Management")
    assert "Search students" in body_text(dash)
    boxes = [i for i in dash.find_elements(By.TAG_NAME, "input")
             if i.is_displayed() and i.get_attribute("type") in ("text", "search")]
    assert boxes


def test_groups_page_matches_backend(dash, groups):
    open_page(dash, "Groups", "Group Management")
    text = body_text(dash)
    assert "Review groups, resolve preferences, and finalize supervision." in text
    assert has_button(dash, "Assign leftover students")   # presence only
    assert f"All groups ({len(groups)})" in text
    for item in groups:
        assert item["name"] in text
        assert f"Group #{item['id']}" in text
        assert f"{item['member_count']} member" in text
        assert ("Locked" if item["is_locked"] else "Open") in text


def test_semesters_page_matches_backend(dash, semesters):
    open_page(dash, "Semesters", "Semester Management")
    text = body_text(dash)
    assert "Create semesters, set deadlines, and select the active semester." in text
    assert has_button(dash, "Create semester")      # presence only
    assert f"All semesters ({len(semesters)})" in text
    if not semesters:
        assert "No semesters yet" in text


def test_thesis_oversight_page_has_main_sections(dash):
    open_page(dash, "Approval", "Thesis Oversight")
    text = body_text(dash)
    assert "Review approved theses and manage publication." in text
    assert "APPROVED THESIS REPOSITORY" in text
    assert "Manuscripts (" in text


@pytest.mark.xfail(
    reason="Observed issue: the Thesis Oversight page shows 'Supervisor "
           "access required' to a logged-in admin")
def test_thesis_oversight_shows_no_access_message_to_admin(dash):
    open_page(dash, "Approval", "Thesis Oversight")
    time.sleep(4)   # the message appears a moment after the page opens
    assert "Supervisor access required" not in body_text(dash)


# ================================================================
# 4. PROFILE MENU AND SIGN OUT
# ================================================================

def test_profile_menu_shows_role_and_sign_out(dash):
    open_profile_menu(dash)
    text = body_text(dash)
    assert "Administrator" in text
    assert "light mode" in text.lower()
    assert "Sign out" in text
    close_menu(dash)


# keep this the LAST test in the file
def test_sign_out_returns_to_login_and_stays_logged_out(logged_in):
    click_nav(logged_in, "Overview")
    wait_for_text(logged_in, DASHBOARD_READY)
    wait_until_text_gone(logged_in, "Loading", timeout=40)
    open_profile_menu(logged_in)
    click_nav(logged_in, "Sign out")
    WebDriverWait(logged_in, 20).until(
        lambda d: d.find_elements(By.ID, "login-email"))
    logged_in.refresh()
    WebDriverWait(logged_in, 20).until(
        lambda d: d.find_elements(By.ID, "login-email"))
    assert DASHBOARD_READY not in body_text(logged_in)
