"""
ProjectSphere - FRONTEND tests for the STUDENT role (Selenium + pytest).

Needs Google Chrome. Credentials come from environment variables, never
from the code:

    $env:TEST_EMAIL="your-student-email"
    $env:TEST_PASSWORD="your-password"
    python -m pytest tests/test_student_ui.py -v

Tests that need a login are skipped automatically when the variables are
not set. Every test is read-only: nothing is created, changed or deleted.
Set HEADLESS=1 to run without opening a visible browser window.
"""
import os
import pytest
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

URL = "https://projectsphere-frontend.vercel.app/"
API_URL = os.getenv("API_BASE_URL", "https://projectsphere-39m1.onrender.com")
EMAIL = os.getenv("TEST_EMAIL")
PASSWORD = os.getenv("TEST_PASSWORD")
WAIT = 45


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


def click_nav(driver, label):
    WebDriverWait(driver, 15).until(
        lambda d: len(visible_clickables(d, label)) > 0)
    visible_clickables(driver, label)[0].click()


def close_menu(driver):
    driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)


def open_menu_item(driver, trigger, item):
    click_nav(driver, trigger)
    WebDriverWait(driver, 10).until(
        lambda d: len(visible_clickables(d, item)) > 0)
    visible_clickables(driver, item)[0].click()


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


def validation_message(driver, element):
    return driver.execute_script(
        "return arguments[0].validationMessage", element)


def make_driver():
    options = webdriver.ChromeOptions()
    if os.getenv("HEADLESS") == "1":
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1400,900")
    return webdriver.Chrome(options=options)


def click_login_submit(driver):
    driver.find_element(
        By.XPATH, "//button[@type='submit' and contains(., 'Sign in')]"
    ).click()


def login_with(driver, email, password):
    driver.find_element(By.ID, "login-email").send_keys(email)
    driver.find_element(By.ID, "login-password").send_keys(password)
    click_login_submit(driver)


def require_credentials():
    if not (EMAIL and PASSWORD):
        pytest.skip("TEST_EMAIL and TEST_PASSWORD are not set")


def click_go_to_dashboard(driver):
    driver.find_element(
        By.XPATH, "//button[contains(., 'Go to dashboard')] | "
                  "//a[contains(., 'Go to dashboard')]").click()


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
    """Browser used by the logged-out tests (login / register pages)."""
    driver = make_driver()
    yield driver
    driver.quit()


@pytest.fixture
def page(browser):
    """Login page in a clean, logged-out state."""
    browser.get(URL)
    browser.execute_script("window.localStorage.clear();"
                           "window.sessionStorage.clear();")
    browser.delete_all_cookies()
    browser.get(URL)
    WebDriverWait(browser, WAIT).until(
        lambda d: d.find_elements(By.ID, "login-email"))
    return browser


@pytest.fixture(scope="module")
def logged_in():
    """One browser, logged in as the student, shared by the tests below."""
    require_credentials()
    driver = make_driver()
    driver.get(URL)
    WebDriverWait(driver, WAIT).until(
        lambda d: d.find_elements(By.ID, "login-email"))
    login_with(driver, EMAIL, PASSWORD)
    wait_for_text(driver, "Go to dashboard")
    click_go_to_dashboard(driver)
    wait_for_text(driver, "Your project journey")
    yield driver
    driver.quit()


@pytest.fixture
def dash(logged_in):
    click_nav(logged_in, "Dashboard")
    wait_for_text(logged_in, "Your project journey")
    return logged_in


def api_headers():
    """Used only to fetch the 'expected' data that the screen must show."""
    r = requests.post(f"{API_URL}/auth/login",
                      json={"email": EMAIL, "password": PASSWORD},
                      timeout=90)
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def api_group():
    require_credentials()
    r = requests.get(f"{API_URL}/groups/me",
                     headers=api_headers(), timeout=60)
    if r.status_code == 404:
        pytest.skip("Account has no group, nothing to compare")
    return r.json()


# ================================================================
# 1. LOGIN PAGE
# ================================================================

def test_login_page_loads(page):
    assert page.title == "projectsphere-frontend"
    text = body_text(page)
    assert "Welcome back" in text
    assert "Sign in" in text
    assert page.find_element(By.ID, "login-email").is_displayed()
    assert page.find_element(By.ID, "login-password").is_displayed()


def test_login_password_field_is_masked(page):
    field = page.find_element(By.ID, "login-password")
    assert field.get_attribute("type") == "password"


def test_login_empty_submit_is_blocked(page):
    click_login_submit(page)
    email = page.find_element(By.ID, "login-email")
    assert validation_message(page, email) != ""
    assert "Signed in successfully" not in body_text(page)


def test_login_invalid_email_format_is_blocked(page):
    login_with(page, "not-an-email", "SomePass@123")
    email = page.find_element(By.ID, "login-email")
    assert validation_message(page, email) != ""
    assert "Signed in successfully" not in body_text(page)


def test_login_wrong_password_shows_error(page):
    login_with(page, EMAIL or "someone@niter.edu.bd", "WrongPass@999")
    wait_for_text(page, "Invalid email or password", timeout=90)
    assert "Signed in successfully" not in body_text(page)


def test_login_unknown_user_shows_same_generic_error(page):
    login_with(page, "nobody.here@niter.edu.bd", "WrongPass@999")
    wait_for_text(page, "Invalid email or password")


def test_login_valid_credentials_shows_welcome(page):
    require_credentials()
    login_with(page, EMAIL, PASSWORD)
    wait_for_text(page, "Signed in successfully")
    text = body_text(page)
    assert "Welcome back," in text
    assert "Student" in text
    assert "Go to dashboard" in text


def test_go_to_dashboard_leaves_login_screen(page):
    require_credentials()
    login_with(page, EMAIL, PASSWORD)
    wait_for_text(page, "Go to dashboard")
    click_go_to_dashboard(page)
    wait_for_text(page, "Your project journey")
    assert "Sign in to manage your capstone and thesis" not in body_text(page)


def test_forgot_password_changes_the_screen(page):
    before = body_text(page)
    page.find_element(
        By.XPATH, "//button[contains(., 'Forgot password?')]").click()
    WebDriverWait(page, 10).until(lambda d: body_text(d) != before)
    assert body_text(page) != before


# ================================================================
# 2. REGISTER PAGE
# ================================================================

def open_register(driver):
    driver.find_element(
        By.XPATH, "//button[contains(., 'Create an account')]").click()
    wait_for_text(driver, "Create your account")


def register_form(driver):
    return driver.find_element(
        By.XPATH, "//form[.//button[contains(., 'Create account')]]")


def test_register_form_opens_with_all_fields(page):
    open_register(page)
    form = register_form(page)
    for name in ["name", "email", "password", "confirm_password",
                 "student_id", "department", "level", "term", "section"]:
        assert form.find_element(By.NAME, name).is_displayed()


def test_register_password_fields_are_masked(page):
    open_register(page)
    form = register_form(page)
    for name in ["password", "confirm_password"]:
        assert form.find_element(By.NAME, name).get_attribute("type") == "password"


def test_register_back_to_sign_in(page):
    open_register(page)
    page.find_element(
        By.XPATH, "//button[contains(., 'Back to sign in')]").click()
    wait_for_text(page, "Welcome back")


def test_register_empty_submit_is_blocked(page):
    open_register(page)
    page.find_element(
        By.XPATH, "//button[@type='submit' and contains(., 'Create account')]"
    ).click()
    name_field = register_form(page).find_element(By.NAME, "name")
    assert validation_message(page, name_field) != ""
    assert "Create your account" in body_text(page)


def test_register_non_university_email_shows_error(page):
    """Uses an example.com address, so no real account can be created."""
    open_register(page)
    data = {
        "name": "UI Test", "email": "someone@example.com",
        "password": "StrongPass@123", "confirm_password": "StrongPass@123",
        "student_id": "CS-0000000", "department": "CSE",
        "level": "4", "term": "1", "section": "A",
    }
    form = register_form(page)
    for name, value in data.items():
        form.find_element(By.NAME, name).send_keys(value)
    page.find_element(
        By.XPATH, "//button[@type='submit' and contains(., 'Create account')]"
    ).click()
    wait_for_text(page, "niter.edu.bd")


# ================================================================
# 3. DASHBOARD
# ================================================================

def test_dashboard_shows_page_subtitle(dash):
    assert "Track your group, proposal, and thesis progress." in body_text(dash)


@pytest.mark.parametrize("label", ["Dashboard", "My Group", "Supervisor",
                                   "Project Management", "More"])
def test_main_menu_item_is_present(dash, label):
    assert len(visible_clickables(dash, label)) > 0


def test_search_box_is_present(dash):
    boxes = dash.find_elements(
        By.XPATH, "//input[contains(@placeholder, 'Search')]")
    assert any(b.is_displayed() for b in boxes)


def test_next_step_card_has_action_buttons(dash):
    text = body_text(dash)
    assert "YOUR NEXT STEP" in text.upper()
    assert "View progress" in text


@pytest.mark.parametrize("stage", ["Group", "Supervisor", "Proposal",
                                   "Tasks", "Final submission"])
def test_project_journey_shows_every_stage(dash, stage):
    assert stage in body_text(dash)


@pytest.mark.parametrize("card", ["Supervisor preferences",
                                  "Proposal Status", "Overall Progress"])
def test_summary_cards_are_present(dash, card):
    assert card in body_text(dash)


def test_refresh_button_keeps_dashboard_visible(dash):
    click_nav(dash, "Refresh")
    wait_for_text(dash, "Your project journey")


def test_student_dashboard_does_not_show_admin_features(dash):
    assert "Admin" not in body_text(dash)


def test_dashboard_shows_group_id_from_backend(dash, api_group):
    assert f"Group #{api_group['id']}" in body_text(dash)


def test_dashboard_group_lock_state_matches_backend(dash, api_group):
    expected = "Group locked" if api_group["is_locked"] else "Not locked"
    assert expected in body_text(dash)


def test_dashboard_shows_member_count_from_backend(dash, api_group):
    assert f"{len(api_group['members'])} member" in body_text(dash)


# ================================================================
# 4. MY GROUP PAGE (read-only: no Lock / Rename / New code / Leave clicks)
# ================================================================

@pytest.fixture
def group_page(dash):
    click_nav(dash, "My Group")
    wait_for_text(dash, "Group Members")
    return dash


def test_group_page_has_main_sections(group_page):
    text = body_text(group_page)
    for expected in ["Manage your capstone or thesis team.", "Group name",
                     "Join code", "Group Members", "Group Status"]:
        assert expected in text


def test_group_page_action_buttons_are_present(group_page, api_group):
    if api_group["is_locked"]:
        pytest.skip("Group is locked, edit buttons are not expected")
    for label in ["Rename group", "New code", "Lock Group"]:
        assert len(visible_clickables(group_page, label)) > 0


def test_group_page_name_matches_backend(group_page, api_group):
    assert api_group["name"] in body_text(group_page)


def test_group_page_join_code_matches_backend(group_page, api_group):
    assert api_group["join_code"] in body_text(group_page)


def test_group_page_members_match_backend(group_page, api_group):
    text = body_text(group_page)
    for member in api_group["members"]:
        assert member["name"] in text
        assert member["email"] in text
    assert f"{len(api_group['members'])} of 3 members" in text


def test_group_page_leader_matches_backend(group_page, api_group):
    leader = next(m for m in api_group["members"]
                  if m["id"] == api_group["leader_id"])
    assert f"Group leader: {leader['name']}" in body_text(group_page)


def test_group_page_status_matches_backend(group_page, api_group):
    expected = "Locked" if api_group["is_locked"] else "Open for members"
    assert expected in body_text(group_page)


# ================================================================
# 5. SUPERVISOR PAGE (read-only: nothing is saved or submitted)
# ================================================================

@pytest.fixture
def supervisor_page(dash):
    click_nav(dash, "Supervisor")
    wait_for_text(dash, "Available Supervisors")
    wait_until_text_gone(dash, "Loading")
    return dash


def test_supervisor_page_has_main_sections(supervisor_page):
    text = body_text(supervisor_page)
    for expected in ["Browse supervisors before ranking your three choices.",
                     "Filter supervisors by research area",
                     "Available Supervisors"]:
        assert expected in text


def test_supervisor_page_filter_lists_research_areas(supervisor_page):
    select = supervisor_page.find_element(By.TAG_NAME, "select")
    options = [o.text for o in select.find_elements(By.TAG_NAME, "option")]
    for area in ["All areas", "Artificial Intelligence", "Data Science",
                 "Software Engineering", "Computer Networks"]:
        assert area in options


def test_supervisor_page_action_buttons_are_present(supervisor_page):
    for label in ["Save group area", "Submit preferences"]:
        assert len(visible_clickables(supervisor_page, label)) > 0


def test_supervisor_page_list_matches_backend(supervisor_page):
    r = requests.get(f"{API_URL}/supervisors",
                     headers=api_headers(), timeout=60)
    supervisors = r.json()
    text = body_text(supervisor_page)
    if not supervisors:
        assert "No supervisors available" in text
    else:
        assert supervisors[0]["name"].lower() in text.lower()


# ================================================================
# 6. DROPDOWN MENUS
# ================================================================

@pytest.mark.parametrize("trigger,items", [
    ("Project Management", ["Proposal", "Final Submission"]),
    ("More", ["Tasks", "Evidence Submission", "Progress",
              "Thesis Repository"]),
])
def test_dropdown_menu_lists_expected_items(dash, trigger, items):
    click_nav(dash, trigger)
    for item in items:
        WebDriverWait(dash, 10).until(
            lambda d, i=item: len(visible_clickables(d, i)) > 0)
    close_menu(dash)


@pytest.mark.parametrize("trigger,item", [
    ("Project Management", "Proposal"),
    ("Project Management", "Final Submission"),
    ("More", "Tasks"),
    ("More", "Evidence Submission"),
    ("More", "Progress"),
    ("More", "Thesis Repository"),
])
def test_dropdown_item_opens_its_own_screen(dash, trigger, item):
    open_menu_item(dash, trigger, item)
    wait_until_text_gone(dash, "Your project journey")
    assert "Your project journey" not in body_text(dash)


@pytest.mark.parametrize("label", ["My Group", "Supervisor"])
def test_menu_navigation_opens_a_different_screen(dash, label):
    click_nav(dash, label)
    wait_until_text_gone(dash, "Your project journey")


def test_dashboard_menu_returns_to_dashboard(dash):
    click_nav(dash, "My Group")
    wait_until_text_gone(dash, "Your project journey")
    click_nav(dash, "Dashboard")
    wait_for_text(dash, "Your project journey")


# ================================================================
# 7. PROFILE MENU
# ================================================================

def test_profile_menu_shows_user_and_options(dash):
    open_profile_menu(dash)
    text = body_text(dash)
    assert "Student" in text
    for option in ["My Profile", "Light mode", "Settings",
                   "Change password", "Sign out"]:
        assert option in text
    close_menu(dash)


def test_my_profile_opens_its_own_screen(dash):
    open_profile_menu(dash)
    click_nav(dash, "My Profile")
    wait_until_text_gone(dash, "Your project journey")


# ================================================================
# 8. SIGN OUT  (keep this the LAST test in the file)
# ================================================================

def test_sign_out_returns_to_login_and_stays_logged_out(logged_in):
    click_nav(logged_in, "Dashboard")
    wait_for_text(logged_in, "Your project journey")
    open_profile_menu(logged_in)
    click_nav(logged_in, "Sign out")
    WebDriverWait(logged_in, 20).until(
        lambda d: d.find_elements(By.ID, "login-email"))
    logged_in.refresh()
    WebDriverWait(logged_in, 20).until(
        lambda d: d.find_elements(By.ID, "login-email"))
    assert "Your project journey" not in body_text(logged_in)
