import requests

def test_health_check(base_url):
    response = requests.get(base_url + "/", timeout=30)
    assert response.status_code == 200