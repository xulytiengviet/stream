"""Authenticated REST + MCP over one ASGI service."""
import os
import hmac
import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, ConfigDict
from .core import Gateway, GatewayError
from .mcp_server import mcp

mcp_app = mcp.streamable_http_app()

@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield

app = FastAPI(title="ViStream", version="1.0.0rc1", lifespan=lifespan)

@app.middleware("http")
async def auth(request: Request, call_next):
    if request.method in ("GET", "HEAD") and request.url.path in ("/health", "/studio", "/studio/", "/studio/index.html", "/studio/style.css", "/studio/studio.mjs"):
        return await call_next(request)
    token = os.environ.get("VISTREAM_TOKEN","")
    supplied = request.headers.get("authorization","")
    if len(token) < 32 or not hmac.compare_digest(supplied.encode(), ("Bearer "+token).encode()):
        return JSONResponse({"error":"Unauthorized"}, status_code=401)
    return await call_next(request)

@app.exception_handler(GatewayError)
async def gateway_error(request, exc):
    return JSONResponse({"error":str(exc)},status_code=exc.status)

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")
class Discover(Strict):
    query: str = Field(max_length=256)
    provider: str = "all"
    limit: int = Field(5,ge=1,le=20)
class File(Strict):
    repo: str
    path: str = "README.md"
    revision: str | None = None
class Splits(Strict):
    dataset: str
class Rows(Splits):
    config: str = "default"
    split: str = "train"
    offset: int = Field(0,ge=0,le=10000000)
    limit: int = Field(10,ge=1,le=50)
class Retrieve(Splits):
    query: str = Field(max_length=256)
    config: str = "default"
    split: str = "train"
    limit: int = Field(5,ge=1,le=20)
class Stream(Splits):
    config: str = "default"
    split: str = "train"
    offset: int = Field(0,ge=0,le=10000000)
    max_rows: int = Field(100,ge=1,le=500)

@app.get("/health")
def health():
    return {"status":"ok","version":"1.0.0rc1"}

@app.post("/v1/discover")
def discover(body: Discover):
    with Gateway() as g: return g.discover(**body.model_dump())
@app.post("/v1/github-file")
def github_file(body: File):
    with Gateway() as g: return g.github_file(**body.model_dump())
@app.post("/v1/hf-splits")
def hf_splits(body: Splits):
    with Gateway() as g: return g.hf_splits(**body.model_dump())
@app.post("/v1/hf-rows")
def hf_rows(body: Rows):
    with Gateway() as g: return g.hf_rows(**body.model_dump())
@app.post("/v1/retrieve")
def retrieve(body: Retrieve):
    with Gateway() as g: return g.retrieve(**body.model_dump())
@app.post("/v1/stream")
def stream(body: Stream):
    def generate():
        try:
            with Gateway() as g:
                for item in g.stream_rows(**body.model_dump()):
                    yield json.dumps({"type":"row","data":item},ensure_ascii=False)+"\n"
            yield '{"type":"end"}\n'
        except GatewayError as e:
            yield json.dumps({"type":"error","status":e.status,"message":str(e)})+"\n"
    return StreamingResponse(generate(),media_type="application/x-ndjson")

from fastapi.staticfiles import StaticFiles
from pathlib import Path

app.mount("/studio", StaticFiles(directory=Path(__file__).parent / "studio", html=True), name="studio")
app.mount("/", mcp_app)

# Declare the same bearer contract in OpenAPI for agent integrations.
from fastapi.openapi.utils import get_openapi

def openapi_schema():
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    schema.setdefault("components", {}).setdefault("securitySchemes", {})["BearerAuth"] = {
        "type": "http", "scheme": "bearer"
    }
    for path, methods in schema["paths"].items():
        if path != "/health":
            for operation in methods.values():
                if isinstance(operation, dict):
                    operation["security"] = [{"BearerAuth": []}]
    app.openapi_schema = schema
    return schema

app.openapi = openapi_schema
