"""Reads one raw file, checks it and saves the clean and rejected rows."""

import json
from typing import Protocol

from ingest.datasets import DATASETS
from ingest.processor import BadFile, Processor


class Store(Protocol):
    def read(self, container: str, name: str) -> bytes: ...
    def write(self, container: str, name: str, body: bytes) -> None: ...


def ingest_file(store: Store, name: str) -> dict:
    dataset, _, filename = name.partition("/")
    if dataset not in DATASETS or not filename:
        raise BadFile(f"no dataset is set up for {name}")

    text = store.read("raw", name).decode("utf-8-sig")
    result = Processor(DATASETS[dataset]).run(text)

    # The output name comes from the input name, so running a file again
    # replaces its output instead of adding duplicates.
    store.write("clean", f"{dataset}/{filename}.jsonl", to_lines(result.good))
    store.write("rejected", f"{dataset}/{filename}.jsonl", to_lines(result.rejected))
    return {"file": name, "good": len(result.good), "rejected": len(result.rejected)}


def to_lines(rows: list[dict]) -> bytes:
    return "\n".join(json.dumps(row) for row in rows).encode()


def blob_name(event: dict) -> str:
    """Get orders/day1.csv out of an Event Grid "blob created" message."""
    return event["subject"].split("/containers/raw/blobs/", 1)[1]
