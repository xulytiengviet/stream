from fastapi.testclient import TestClient
from vistream.api import app

def test_studio_static_no_token(monkeypatch):
    monkeypatch.delenv("VISTREAM_TOKEN", raising=False)
    with TestClient(app) as c:
        assert "ViStream" in c.get("/studio/").text
        assert c.get("/studio/studio.mjs").status_code == 200
        assert c.get("/studio/style.css").status_code == 200
        assert c.post("/v1/discover", json={"query":"Vietnamese"}).status_code == 401
        assert c.get("/studio/unknown").status_code == 401
