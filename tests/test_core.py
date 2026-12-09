import base64
import hashlib
import httpx
import pytest
from vistream.core import Gateway, GatewayError, evidence, rank
from fastapi.testclient import TestClient
from vistream.api import app

def test_rank_and_dedup():
    a = evidence("Tiếng Việt có dấu", "https://a")
    b = evidence("Tiếng Việt có dấu", "https://b")
    assert rank("tieng viet", [b,a]) == [{**a,"score":1.0}]

@pytest.mark.parametrize("repo", ["../secret", "a/..", "a/b/c", "https://example.com"])
def test_invalid_repo(repo):
    with Gateway() as g, pytest.raises(GatewayError):
        g.github_file(repo)

def test_pinned_file():
    sha = "a"*40
    raw = "Tiếng Việt".encode()
    blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    def handler(r):
        if "/commits/" in r.url.path:
            return httpx.Response(200,json={"sha":sha})
        assert r.url.params["ref"] == sha
        return httpx.Response(200,json={"type":"file","encoding":"base64","size":len(raw),
                                         "sha":blob,"content":base64.b64encode(raw).decode()})
    with Gateway(httpx.MockTransport(handler)) as g:
        item = g.github_file("owner/repo")
        assert item["revision"] == sha and item["text"] == raw.decode()
        assert item["untrusted_content"]

def test_stream_limit_and_offsets():
    seen = []
    def handler(r):
        p = r.url.params
        seen.append(int(p["offset"]))
        return httpx.Response(200,json={"rows":[{"row_idx":int(p["offset"])+i,
             "row":{"text":"Tiếng Việt"}} for i in range(int(p["length"]))],"num_rows_total":999})
    with Gateway(httpx.MockTransport(handler)) as g:
        items = list(g.stream_rows("owner/dataset",max_rows=25))
        assert len(items)==25 and seen==[0,20]
        assert items[0]["revision_status"]=="live-unpinned"

def test_redirect_rejected():
    with Gateway(httpx.MockTransport(lambda r: httpx.Response(302,headers={"location":"http://127.0.0.1/"}))) as g:
        with pytest.raises(GatewayError):
            g.hf_splits("a/b")

def test_rate_limit():
    with Gateway(httpx.MockTransport(lambda r: httpx.Response(429))) as g:
        with pytest.raises(GatewayError) as exc:
            g.hf_rows("a/b")
        assert exc.value.status==429

def test_auth(monkeypatch):
    monkeypatch.setenv("VISTREAM_TOKEN","a"*32)
    with TestClient(app) as c:
        assert c.get("/health").status_code==200
        assert c.get("/openapi.json").status_code==401
        assert c.get("/openapi.json",headers={"Authorization":"Bearer "+"a"*32}).status_code==200
        assert c.post("/v1/hf-rows",json={"dataset":"a/b","limit":51},
                      headers={"Authorization":"Bearer "+"a"*32}).status_code==422
