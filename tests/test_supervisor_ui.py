"""
ProjectSphere - FRONTEND tests for the SUPERVISOR role (Selenium + pytest).

Credentials come from environment variables, never from the code:

    $env:SUPERVISOR_EMAIL="supervisor-email"
    $env:SUPERVISOR_PASSWORD="supervisor-password"
    python -m pytest tests/test_supervisor_ui.py -v

Tests are skipped automatically when the variables are not set.
Every test is read-only: nothing is created, changed, approved or deleted
(for example the "Create task" button is checked for presence, never clicked).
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
EMAIL = os.getenv("SUPERVISOR_EMAIL")
PASSWORD = os.getenv("SUPERVISOR_PASSWORD")
WAIT = 45

DASHBOARD_READY = "Review proposals, manage assigned groups, and track student work."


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
        pytest.skip("SUPERVISOR_EMAIL and SUPERVISOR_PASSWORD are not set")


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
    click_nav(logged_in, "Dashboard")
    wait_for_text(logged_in, DASHBOARD_READY)
    return logged_in


@pytest.fixture(scope="module")
def groups():
    require_credentials()
    return api_get("/supervisors/me/groups")


def open_page(driver, menu_label, ready_text):
    click_nav(driver, menu_label)
    wait_for_text(driver, ready_text)
    wait_until_text_gone(driver, "Loading", timeout=40)   # data has arrived
    return driver


# ================================================================
# 1. LOGIN
# ================================================================

def test_login_shows_welcome_with_supervisor_role(page):
    login_with(page, EMAIL, PASSWORD)
    wait_for_text(page, "Signed in successfully")
    text = body_text(page)
    assert "Welcome back," in text
    assert "Supervisor" in text
    assert has_button(page, "Close")


def test_wrong_password_shows_error(page):
    login_with(page, EMAIL, "WrongPass@999")
    wait_for_text(page, "Invalid email or password")
    assert "Signed in successfully" not in body_text(page)


def test_close_button_opens_the_supervisor_dashboard(page):
    login_with(page, EMAIL, PASSWORD)
    wait_for_text(page, "Signed in successfully")
    click_close(page)
    wait_for_text(page, DASHBOARD_READY)
    assert "Sign in to manage your capstone and thesis" not in body_text(page)


# ================================================================
# 2. DASHBOARD
# ================================================================

@pytest.mark.parametrize("label", ["Dashboard", "My Groups", "Proposals",
                                   "Tasks", "Thesis"])
def test_main_menu_item_is_present(dash, label):
    assert len(visible_clickables(dash, label)) > 0


def test_dashboard_sections_are_present(dash):
    text = body_text(dash)
    for expected in [DASHBOARD_READY, "Assigned Groups", "Pending Proposals",
                     "Thesis Reviews", "Pending Proposal Reviews"]:
        assert expected in text
    assert "REVIEW WORKSPACE" in text.upper()


def test_dashboard_shortcut_buttons_are_present(dash):
    assert has_button(dash, "View my groups")
    assert has_button(dash, "Review proposals")


def test_supervisor_dashboard_hides_student_and_admin_content(dash):
    text = body_text(dash)
    assert "Your project journey" not in text
    assert "Lock Group" not in text
    assert "ADMIN PORTAL" not in text


def test_assigned_groups_count_matches_backend(dash, groups):
    pattern = rf"Assigned Groups\s+{len(groups)}\s+Your assigned student groups"
    assert re.search(pattern, body_text(dash))


@pytest.mark.xfail(
    reason="Observed issue: the greeting uses the first word of the name, "
           "so 'DR. SADIK HASAN' is greeted as 'Welcome back, DR.!'")
def test_greeting_shows_a_real_first_name(dash):
    assert "Welcome back, DR.!" not in body_text(dash)


# ================================================================
# 3. MY GROUPS
# ================================================================

@pytest.fixture
def groups_page(dash):
    return open_page(dash, "My Groups",
                     "View the student groups currently assigned to you.")


def test_my_groups_page_has_main_sections(groups_page):
    text = body_text(groups_page)
    for expected in ["SUPERVISOR PORTAL", "My Groups", "Assigned Groups",
                     "Back to dashboard"]:
        assert expected in text


def test_my_groups_page_matches_backend(groups_page, groups):
    text = body_text(groups_page)
    assert f"{len(groups)} group" in text
    for group in groups:
        assert group["name"] in text
        assert f"Group #{group['id']}" in text
        assert group["join_code"] in text
        assert ("Locked" if group["is_locked"] else "Open") in text


def test_my_groups_back_to_dashboard_link(groups_page):
    groups_page.find_element(
        By.XPATH, "//*[self::a or self::button]"
                  "[contains(., 'Back to dashboard')]").click()
    wait_for_text(groups_page, DASHBOARD_READY)


# ================================================================
# 4. PROPOSALS, TASKS, THESIS
# ================================================================

def test_proposals_page_has_main_sections(dash):
    open_page(dash, "Proposals", "Proposal Reviews")
    text = body_text(dash)
    for expected in [
            "Review submitted student proposal topics and provide feedback.",
            "REVIEW QUEUE", "Pending Proposals"]:
        assert expected in text


def test_tasks_page_has_the_create_task_form(dash, groups):
    open_page(dash, "Tasks",
              "Create and manage tasks for your assigned student groups.")
    text = body_text(dash)
    for expected in ["CREATE TASK", "Assigned group", "Task title",
                     "Description", "Deadline", "TASK LIST"]:
        assert expected in text
    assert has_button(dash, "Create task")      # presence only, never clicked
    for group in groups:
        assert f"{group['name']} · Group #{group['id']}" in text


@pytest.mark.xfail(
    reason="Observed issue: the assigned supervisor sees 'Not a member of "
           "this group' in the task list of their own group")
def test_tasks_page_shows_no_access_error_for_assigned_group(dash):
    open_page(dash, "Tasks", "TASK LIST")
    time.sleep(4)   # let the task list finish loading
    assert "Not a member of this group" not in body_text(dash)


def test_thesis_page_has_main_sections(dash):
    open_page(dash, "Thesis", "Thesis Reviews")
    text = body_text(dash)
    for expected in [
            "Review final thesis manuscripts submitted by your groups.",
            "REVIEW QUEUE", "Pending theses"]:
        assert expected in text


# ================================================================
# 5. PROFILE MENU AND SIGN OUT
# ================================================================

def test_profile_menu_shows_role_and_options(dash):
    open_profile_menu(dash)
    text = body_text(dash)
    assert "Supervisor" in text
    for option in ["Light mode", "Profile & settings", "Sign out"]:
        assert option in text
    close_menu(dash)


# keep this the LAST test in the file
def test_sign_out_returns_to_login_and_stays_logged_out(logged_in):
    click_nav(logged_in, "Dashboard")
    wait_for_text(logged_in, DASHBOARD_READY)
    open_profile_menu(logged_in)
    click_nav(logged_in, "Sign out")
    WebDriverWait(logged_in, 20).until(
        lambda d: d.find_elements(By.ID, "login-email"))
    logged_in.refresh()
    WebDriverWait(logged_in, 20).until(
        lambda d: d.find_elements(By.ID, "login-email"))
    assert DASHBOARD_READY not in body_text(logged_in)
