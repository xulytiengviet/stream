from fastapi.testclient import TestClient
from vistream.api import app

def test_studio_static_no_token(monkeypatch):
    # REST/static checks do not require MCP lifespan. The MCP session manager
    # is one-shot; test_auth already exercises startup/shutdown.
    monkeypatch.delenv("VISTREAM_TOKEN", raising=False)
    c = TestClient(app)
    try:
        page = c.get("/studio/")
        assert page.status_code == 200 and "ViStream" in page.text
        assert c.get("/studio").status_code == 200
        assert c.get("/studio/studio.mjs").status_code == 200
        assert c.get("/studio/style.css").status_code == 200
        assert c.post("/v1/discover", json={"query":"Vietnamese"}).status_code == 401
        assert c.get("/studio/unknown").status_code == 401
    finally:
        c.close()
