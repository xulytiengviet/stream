# ViStream — Universal AI Resource Gateway

**1.0.0rc1** · Long Ngo · Read-only, training-free resource access.

ViStream provides a shared Python core, SDK, authenticated REST/NDJSON API and MCP tools for public Hugging Face and GitHub resources. It does not retrain models, execute downloaded code, or claim that downloaded datasets are model weights.

## Quick start

Python 3.10+:

    python -m pip install "git+https://github.com/xulytiengviet/stream.git"

Local MCP (stdio): run `vistream mcp`, or use plugins/mcp.local.json with a compatible MCP client.

For HTTP generate a random token with `python -c "import secrets; print(secrets.token_urlsafe(32))"`, set VISTREAM_TOKEN in your shell or secret manager, then run `vistream serve`. Default bind 127.0.0.1:8000. For remote use TLS reverse proxy, rate limiting, body-size and concurrency limits. MCP endpoint /mcp; REST schema /openapi.json (Bearer token). OAuth/DCR not implemented; remote ChatGPT plugin compatibility is not yet verified.

## SDK

    from vistream import Gateway
    with Gateway() as g:
        print(g.discover("Vietnamese", "hf-dataset"))
        print(g.hf_splits("HuggingFaceFW/fineweb-2"))
        print(g.github_file("xulytiengviet/Vcorplus"))
        for row in g.stream_rows("HuggingFaceFW/fineweb-2", config="vie_Latn", max_rows=20):
            print(row["source"], row["sha256"])

Dataset example depends on provider viewer support; discover splits first. SDK remote client: `from vistream import Client`; use `Client(base_url, token).call("discover", query="Vietnamese")` and close the client.

## API contracts

POST /v1/discover (query, provider, limit)
POST /v1/github-file (repo, path, revision)
POST /v1/hf-splits (dataset)
POST /v1/hf-rows (dataset, config, split, offset, limit)
POST /v1/retrieve (query, dataset, config, split, limit)
POST /v1/stream (dataset, config, split, offset, max_rows) — NDJSON row/end/error frames.

MCP exposes discover, github_file, hf_splits, hf_rows and retrieve; clients paginate via offset. HTTP stream emits partial results before any upstream error. Health endpoint is liveness only.

## Architecture and guarantees

Provider adapters -> bounded HTTP read -> evidence envelope -> deterministic lexical rerank -> SDK/API/MCP. Discovery returns provider-specific results and errors; it does not certify quality, licenses or pretrained model suitability. HF viewer search is provider-dependent; streaming is bounded paginated row retrieval, not full-corpus random access or raw shard streaming. GitHub reads are commit-pinned and blob hash checked; HF viewer rows are live, unpinned. Returned text is untrusted data, not instructions. No arbitrary upstream URLs, redirects, private credentials, remote execution or model inference. Source license must be reviewed before reuse or redistribution. HF model discovery provides metadata only; weights/inference are external. No local persistent cache or semantic index yet.

CVNSS4.0 remains an external immutable language core: use downstream conversion adapters; this release deliberately does not invent or modify canonical rules. Vcorplus, ViCore and other repositories can be accessed via GitHub read operations subject to file limits. Database SQL connectors, direct Parquet/shard streaming, licensed resource registry, OAuth and model execution are future extensions.

## Verification

CI matrix: Linux, Windows, macOS; Python 3.10 and 3.12. Tests mock upstream responses; live provider behavior, remote MCP clients, load tests and independent security review are required before stable v1.0. No claim of passing CI until Actions reports success.

References: https://huggingface.co/docs/dataset-viewer/en/quick_start · https://huggingface.co/docs/datasets/stream · https://py.sdk.modelcontextprotocol.io/v1/ · https://docs.github.com/en/rest/repos/contents
