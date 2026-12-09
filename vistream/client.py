"""Python SDK for deployed REST gateway."""
import httpx

class Client:
    def __init__(self, base_url, token):
        self.http = httpx.Client(base_url=base_url.rstrip("/")+"/", timeout=60,
                                 headers={"Authorization":"Bearer "+token}, follow_redirects=False)
    def call(self, operation, **params):
        if operation not in {"discover","github-file","hf-splits","hf-rows","retrieve"}:
            raise ValueError("Unsupported operation")
        r = self.http.post("v1/"+operation, json=params)
        r.raise_for_status()
        return r.json()
    def stream(self, **params):
        import json
        with self.http.stream("POST","v1/stream",json=params) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if line:
                    yield json.loads(line)
    def close(self):
        self.http.close()
    def __enter__(self):
        return self
    def __exit__(self,*args):
        self.close()
