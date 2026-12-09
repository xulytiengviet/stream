"""Shared read-only core. Remote text is evidence, never executable instructions."""
import base64
import hashlib
import json
import re
import unicodedata
from urllib.parse import quote
import httpx

HF = "https://huggingface.co"
VIEW = "https://datasets-server.huggingface.co"
GH = "https://api.github.com"
MAX_RESPONSE = 4 * 1024 * 1024
MAX_FILE = 256 * 1024
SEG = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
SHA = re.compile(r"^[0-9a-f]{40}$")

class GatewayError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

def segment(value):
    if not isinstance(value, str) or not SEG.fullmatch(value) or value in (".", ".."):
        raise GatewayError("Invalid identifier")
    return value

def repo_id(value):
    if not isinstance(value, str) or len(value.split("/")) != 2:
        raise GatewayError("Expected owner/repo")
    return "/".join(segment(s) for s in value.split("/"))

def bounded(n, low=1, high=50):
    if type(n) is not int or not low <= n <= high:
        raise GatewayError(f"Expected integer in [{low}, {high}]")
    return n

def query_text(q):
    if not isinstance(q, str) or not q.strip() or len(q) > 256:
        raise GatewayError("Query must contain 1-256 characters")
    return unicodedata.normalize("NFC", q.strip())

def evidence(text, source, revision=None, **metadata):
    return {"text": text, "source": source, "revision": revision,
            "sha256": hashlib.sha256(text.encode()).hexdigest(),
            "untrusted_content": True, **metadata}

def tokens(text):
    s = unicodedata.normalize("NFD", text.casefold()).replace("đ", "d")
    return set(re.findall(r"\w+", "".join(c for c in s if not unicodedata.combining(c))))

def rank(query, items, limit=10):
    """Bounded accent-insensitive lexical overlap, not semantic search."""
    q = tokens(query_text(query))
    bounded(limit)
    unique = {}
    for item in items:
        t = tokens(item["text"])
        score = len(q & t) / max(1, len(q))
        if score:
            key = item["sha256"]
            candidate = {**item, "score": score}
            if key not in unique or item["source"] < unique[key]["source"]:
                unique[key] = candidate
    return sorted(unique.values(), key=lambda x: (-x["score"], x["source"], x["sha256"]))[:limit]

class Gateway:
    """Public resources only. No token forwarding, no arbitrary URL or code execution."""
    def __init__(self, transport=None):
        self.http = httpx.Client(transport=transport, timeout=httpx.Timeout(20, connect=5),
                                 follow_redirects=False, trust_env=False,
                                 headers={"User-Agent": "ViStream/1.0rc1", "Accept": "application/json"},
                                 limits=httpx.Limits(max_connections=8, max_keepalive_connections=4))
    def close(self):
        self.http.close()
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.close()
    def _get(self, origin, path, params=None):
        if origin not in (HF, VIEW, GH) or not path.startswith("/") or path.startswith("//"):
            raise GatewayError("Unsupported upstream")
        try:
            with self.http.stream("GET", origin + path, params=params) as r:
                if r.status_code != 200:
                    status = r.status_code if r.status_code in (404, 429) else 502
                    if r.status_code == 403 and r.headers.get("x-ratelimit-remaining") == "0":
                        status = 429
                    raise GatewayError("Upstream HTTP " + str(r.status_code), status)
                data = bytearray()
                for block in r.iter_bytes(chunk_size=65536):
                    data.extend(block)
                    if len(data) > MAX_RESPONSE:
                        raise GatewayError("Upstream response too large", 413)
            return json.loads(data)
        except (httpx.HTTPError, ValueError, UnicodeError) as exc:
            raise GatewayError("Upstream response unavailable or malformed", 502) from exc

    def discover(self, query, provider="all", limit=5):
        q = query_text(query)
        bounded(limit, 1, 20)
        if provider not in ("all", "hf-model", "hf-dataset", "github"):
            raise GatewayError("Unknown provider")
        out, errors = [], []
        for kind in ("hf-model", "hf-dataset", "github"):
            if provider not in ("all", kind):
                continue
            try:
                if kind == "github":
                    # Search repositories, not source-code contents.
                    data = self._get(GH, "/search/repositories", {"q": q, "per_page": limit})
                    for row in data.get("items", [])[:limit]:
                        if not row.get("private", True):
                            rid = repo_id(row["full_name"])
                            out.append({"provider": kind, "id": rid, "url": "https://github.com/"+rid,
                                        "description": (row.get("description") or "")[:500],
                                        "license": (row.get("license") or {}).get("spdx_id"),
                                        "revision": None, "untrusted_content": True})
                else:
                    route = "models" if kind == "hf-model" else "datasets"
                    data = self._get(HF, "/api/"+route, {"search": q, "limit": limit})
                    for row in data[:limit]:
                        if row.get("private") or row.get("gated"):
                            continue
                        rid = row.get("id")
                        if not isinstance(rid, str):
                            continue
                        out.append({"provider": kind, "id": rid,
                                    "url": HF + ("/datasets/" if route == "datasets" else "/") + quote(rid, safe="/"),
                                    "license": [s[8:] for s in (row.get("tags") or []) if s.startswith("license:")],
                                    "revision": row.get("sha"), "untrusted_content": True})
            except GatewayError as exc:
                errors.append({"provider": kind, "status": exc.status, "message": str(exc)})
        return {"results": out, "errors": errors, "complete": not errors}

    def github_file(self, repo, path="README.md", revision=None):
        rid = repo_id(repo)
        if not isinstance(path, str) or len(path) > 512:
            raise GatewayError("Invalid path")
        path = "/".join(segment(p) for p in path.split("/"))
        if revision is not None and (not isinstance(revision, str) or not SHA.fullmatch(revision)):
            raise GatewayError("Revision must be a full commit SHA")
        commit = self._get(GH, "/repos/"+rid+"/commits/"+(revision or "HEAD"))
        sha = commit.get("sha", "")
        if not SHA.fullmatch(sha) or (revision and sha != revision):
            raise GatewayError("Unresolved commit", 502)
        row = self._get(GH, "/repos/"+rid+"/contents/"+quote(path, safe="/"), {"ref": sha})
        if not isinstance(row, dict) or row.get("type") != "file" or row.get("encoding") != "base64" or row.get("size", MAX_FILE+1) > MAX_FILE:
            raise GatewayError("Only bounded UTF-8 files are supported", 413)
        try:
            raw = base64.b64decode("".join(row["content"].split()), validate=True)
            if len(raw) > MAX_FILE:
                raise ValueError("large")
            text = raw.decode("utf-8")
            if "\x00" in text or text.startswith("version https://git-lfs.github.com/spec/v1"):
                raise ValueError("binary or pointer")
            git_sha = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            if git_sha != row.get("sha"):
                raise ValueError("blob checksum mismatch")
        except (ValueError, KeyError, UnicodeError) as exc:
            raise GatewayError("Invalid or unsupported file", 422) from exc
        return evidence(text, "https://github.com/"+rid+"/blob/"+sha+"/"+quote(path,safe="/"), sha,
                        provider="github", blob_sha=git_sha, license_status="unverified")

    def hf_splits(self, dataset):
        rid = repo_id(dataset)
        data = self._get(VIEW, "/splits", {"dataset": rid})
        return {"dataset": rid, "splits": (data.get("splits") or [])[:100],
                "pending": data.get("pending", []), "failed": data.get("failed", [])}

    def hf_rows(self, dataset, config="default", split="train", offset=0, limit=10, query=None):
        rid = repo_id(dataset)
        segment(config)
        segment(split)
        bounded(offset, 0, 10_000_000)
        bounded(limit, 1, 50)
        params = {"dataset":rid, "config":config, "split":split, "offset":offset,"length":limit}
        if query is not None:
            params["query"] = query_text(query)
        data = self._get(VIEW, "/search" if query is not None else "/rows", params)
        results = []
        for r in data.get("rows", [])[:limit]:
            row = r.get("row", {})
            # Exclude binary/media payloads; bound evidence text.
            text = json.dumps({k:v[:4000] for k,v in row.items() if isinstance(v,str)},
                              ensure_ascii=False, sort_keys=True)[:8000]
            results.append(evidence(text, HF+"/datasets/"+rid+"/viewer/"+quote(config)+"/"+quote(split),
                                    provider="hf-dataset", dataset=rid, config=config, split=split,
                                    row_idx=r.get("row_idx"), revision_status="live-unpinned",
                                    license_status="unverified", truncated_cells=r.get("truncated_cells", [])))
        return {"results":results, "offset":offset, "returned":len(results),
                "total":data.get("num_rows_total"), "partial":data.get("partial"),
                "revision_status":"live-unpinned"}

    def stream_rows(self, dataset, config="default", split="train", offset=0, max_rows=100):
        bounded(max_rows, 1, 500)
        bounded(offset, 0, 10_000_000)
        remaining = max_rows
        while remaining:
            page = self.hf_rows(dataset, config, split, offset, min(remaining, 20))
            for item in page["results"]:
                yield item
            n = page["returned"]
            if not n:
                break
            offset += n
            remaining -= n
            if page["total"] is not None and offset >= page["total"]:
                break

    def retrieve(self, query, dataset, config="default", split="train", limit=5):
        """Use upstream full-text search where supported; never imply exhaustive coverage."""
        bounded(limit, 1, 20)
        page = self.hf_rows(dataset, config, split, limit=min(50, limit*3), query=query)
        return {"results":rank(query, page["results"], limit), "method":"upstream-text-search+lexical-rerank",
                "coverage":"provider-dependent; not semantic or exhaustive", "partial":page["partial"]}
