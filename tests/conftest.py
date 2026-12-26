import os
import pytest
import requests

BASE_URL = os.getenv("API_BASE_URL", "https://projectsphere-39m1.onrender.com")


@pytest.fixture(scope="session")
def base_url():
    # Render free tier sleeps, so wake the server up first
    r = requests.get(BASE_URL + "/", timeout=90)
    if r.status_code == 429:
        pytest.skip("Server is rate limiting this machine (HTTP 429). "
                    "Wait a while and run again.")
    return BASE_URL