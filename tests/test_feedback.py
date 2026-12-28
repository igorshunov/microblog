"""Feedback must remain available independently of a successful login."""

from pathlib import Path

from app.errors.handlers import FEEDBACK_URL


def test_offline_contact_matches_login_and_registration(client):
    root = Path(__file__).resolve().parents[1]
    assert FEEDBACK_URL == "https://github.com/igorshunov/microblog/issues"
    for path in ["README.md", "docs/mcp.md"]:
        assert FEEDBACK_URL in (root / path).read_text(encoding="utf-8")
    for path in ["/auth/login", "/auth/register", "/missing"]:
        response = client.get(path, headers={"Accept": "text/html"})
        assert FEEDBACK_URL in response.get_data(as_text=True)
    client.get("/language/ru?next=/auth/login")
    assert "Напишите автору" in client.get("/auth/login").get_data(as_text=True)


def test_api_contact_without_changing_json(client, alice, bearer):
    headers = bearer(alice)
    for response, code in (
        (client.get("/api/posts", headers=headers), 200),
        (client.get("/api/posts"), 401),
        (client.get("/api/not-present"), 404),
    ):
        assert response.status_code == code
        assert f'<{FEEDBACK_URL}>; rel="help"' in response.headers["Link"]
        assert "X-Request-ID" not in response.headers
        assert response.is_json
        assert FEEDBACK_URL not in response.get_data(as_text=True)


def test_error_reference_in_response_and_log(app, caplog):
    @app.route("/api/unexpected-error")
    @app.route("/unexpected-error")
    def broken():
        raise RuntimeError("private test detail")

    app.config["PROPAGATE_EXCEPTIONS"] = False
    with app.test_client() as client:
        refs = set()
        for path in ["/api/unexpected-error", "/unexpected-error"]:
            response = client.get(path, headers={"Accept": "text/html"})
            assert response.status_code == 500
            ref = response.headers["X-Request-ID"]
            assert len(ref) == 32 and ref in caplog.text
            refs.add(ref)
            assert FEEDBACK_URL in response.headers["Link"]
            text = response.get_data(as_text=True)
            assert "private test detail" not in text
            if not response.is_json:
                assert ref in text and FEEDBACK_URL in text
        assert len(refs) == 2
