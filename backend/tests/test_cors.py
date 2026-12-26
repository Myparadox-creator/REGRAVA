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


def test_allowlisted_origin_allowed_with_credentials():
    response = client.options(
        "/",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.headers.get("access-control-allow-credentials") == "true"


def test_frontend_and_vercel_env_origins_are_allowlisted(monkeypatch):
    import importlib

    import app.config as config

    monkeypatch.setenv("GITHUB_FRONTEND_URL", "https://frontend.example.com/")
    monkeypatch.setenv("VERCEL_URL", "regrava-git-main.vercel.app")
    monkeypatch.setenv("VERCEL_BRANCH_URL", "regrava-branch.vercel.app")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "regrava.vercel.app")
    try:
        reloaded = importlib.reload(config)
        assert "https://frontend.example.com" in reloaded.Settings().CORS_ORIGINS
        assert "https://regrava-git-main.vercel.app" in reloaded.Settings().CORS_ORIGINS
        assert "https://regrava-branch.vercel.app" in reloaded.Settings().CORS_ORIGINS
        assert "https://regrava.vercel.app" in reloaded.Settings().CORS_ORIGINS
    finally:
        monkeypatch.undo()
        importlib.reload(config)
