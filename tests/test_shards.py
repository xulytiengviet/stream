
import sys
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from vistream import stream_dataset, GatewayError

def test_pinned_stream(monkeypatch):
    sha = "a"*40
    def loader(*args, **kwargs):
        assert kwargs["streaming"] is True
        assert kwargs["revision"] == sha and kwargs["token"] is False
        return iter([{"text":"tiếng Việt"}]*3)
    monkeypatch.setitem(sys.modules,"datasets",SimpleNamespace(load_dataset=loader))
    with patch("vistream.shards.Gateway._get", return_value={"sha":sha,"private":False,"gated":False}):
        rows = list(stream_dataset("a/b",sha,max_rows=2))
    assert len(rows)==2 and rows[0]["revision"]==sha

def test_unpinned_denied():
    with pytest.raises(GatewayError):
        list(stream_dataset("a/b","main"))
