from fastapi.testclient import TestClient

import app.main as main_module


def test_ui_page_serves_html_without_browser_storage():
    client = TestClient(main_module.app)
    response = client.get("/ui")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    body = response.text

    for forbidden in (
        "localStorage.setItem",
        "localStorage.getItem",
        "sessionStorage.setItem",
        "sessionStorage.getItem",
        "document.cookie",
    ):
        assert forbidden not in body

def test_ui_has_no_bom():
    client = TestClient(main_module.app)
    content = client.get("/ui").content

    assert not content.startswith(b"\xef\xbb\xbf")
    assert not content.startswith(b"\xff\xfe")
    assert not content.startswith(b"\xfe\xff")