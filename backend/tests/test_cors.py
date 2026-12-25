from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_wildcard_vercel_origin_not_allowed_with_credentials():
    response = client.options(
        "/",
        headers={
            "Origin": "https://evil-app.vercel.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers.get("access-control-allow-origin") != "https://evil-app.vercel.app"
    assert not (
        response.headers.get("access-control-allow-origin") == "https://evil-app.vercel.app"
        and response.headers.get("access-control-allow-credentials") == "true"
    )
