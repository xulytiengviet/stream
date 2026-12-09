"""Opt-in local SDK streaming: trusted public dataset, pinned commit, no training.
Not exposed to remote agents: local operator controls resource and network budgets.
"""
from itertools import islice
import json
from .core import Gateway, GatewayError, SHA, HF, repo_id, segment, bounded, evidence

def stream_dataset(dataset, revision, config=None, split="train", max_rows=100):
    """Yield bounded textual rows from HF datasets' actual iterable streaming loader.

    Operator must review dataset/license before calling. Full corpus bytes transferred
    are not guaranteed by the row limit; underlying shard sizes and network vary.
    """
    rid = repo_id(dataset)
    if not isinstance(revision, str) or not SHA.fullmatch(revision):
        raise GatewayError("A full dataset commit SHA is mandatory")
    bounded(max_rows,1,10000)
    segment(split)
    if config is not None:
        segment(config)
    with Gateway() as g:
        meta = g._get(HF, "/api/datasets/"+rid+"/revision/"+revision)
    if meta.get("sha") != revision or meta.get("private") or meta.get("gated"):
        raise GatewayError("Dataset must be public, ungated and pinned")
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise GatewayError("Install vistream-gateway[stream]") from exc
    # datasets>=4 no longer supports dataset loading scripts.
    rows = load_dataset(rid, name=config, split=split, revision=revision,
                        streaming=True, token=False)
    for i, row in enumerate(islice(rows,max_rows)):
        text = json.dumps({k:v[:4000] for k,v in row.items() if isinstance(v,str)},
                          ensure_ascii=False, sort_keys=True)[:8000]
        yield evidence(text, HF+"/datasets/"+rid+"/tree/"+revision, revision,
                       provider="hf-shard", dataset=rid, config=config, split=split,
                       stream_ordinal=i, license_status="operator-review-required",
                       projection="string fields only; bounded text")
