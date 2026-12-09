import argparse
import os

def main():
    parser = argparse.ArgumentParser(prog="vistream")
    parser.add_argument("mode", choices=["serve","mcp"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.mode == "mcp":
        from .mcp_server import mcp
        mcp.run(transport="stdio")
    else:
        if len(os.getenv("VISTREAM_TOKEN","")) < 32:
            parser.error("Set VISTREAM_TOKEN to a random secret of at least 32 characters")
        import uvicorn
        uvicorn.run("vistream.api:app",host=args.host,port=args.port,limit_concurrency=16)
