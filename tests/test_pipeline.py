import json

import pytest

from ingest.pipeline import blob_name, ingest_file
from ingest.processor import BadFile


class MemoryStore:
    def __init__(self, **raw):
        self.files = dict(raw)

    def read(self, container, name):
        return self.files[f"{container}/{name}"]

    def write(self, container, name, body):
        self.files[f"{container}/{name}"] = body

    def rows(self, name):
        return [json.loads(line) for line in self.files[name].splitlines()]


ORDERS = b"order_id,customer_id,amount,status\nA1,C1,250,placed\nA2,C2,-1,placed\n"
CUSTOMERS = b"customer_id,email,signup_date\nC1,a@b.com,2026-01-05\nC2,nope,2026-01-05\n"


def test_orders_are_split_into_clean_and_rejected():
    store = MemoryStore(**{"raw/orders/day1.csv": ORDERS})
    summary = ingest_file(store, "orders/day1.csv")
    assert summary == {"file": "orders/day1.csv", "good": 1, "rejected": 1}
    assert store.rows("clean/orders/day1.csv.jsonl")[0]["order_id"] == "A1"
    assert store.rows("rejected/orders/day1.csv.jsonl")[0]["row"]["order_id"] == "A2"


def test_customers_use_their_own_rules():
    store = MemoryStore(**{"raw/customers/c.csv": CUSTOMERS})
    assert ingest_file(store, "customers/c.csv")["good"] == 1
    assert store.rows("rejected/customers/c.csv.jsonl")[0]["reasons"] == [
        "email is not an email address"
    ]


def test_payments_can_break_two_rules_at_once():
    body = b"payment_id,order_id,amount,method\nP1,A1,99.50,upi\nP2,A2,5.123,cheque\n"
    store = MemoryStore(**{"raw/payments/p.csv": body})
    assert ingest_file(store, "payments/p.csv")["good"] == 1
    assert store.rows("rejected/payments/p.csv.jsonl")[0]["reasons"] == [
        "amount has more than 2 decimals",
        "method must be one of card, upi, netbanking",
    ]


def test_running_a_file_twice_does_not_duplicate_it():
    store = MemoryStore(**{"raw/orders/day1.csv": ORDERS})
    ingest_file(store, "orders/day1.csv")
    ingest_file(store, "orders/day1.csv")
    assert len(store.rows("clean/orders/day1.csv.jsonl")) == 1
    assert len(store.files) == 3


@pytest.mark.parametrize("name", ["refunds/day1.csv", "orders", "orders/"])
def test_unknown_dataset_fails_loudly(name):
    with pytest.raises(BadFile):
        ingest_file(MemoryStore(), name)


def test_blob_name_keeps_folders():
    subject = "/blobServices/default/containers/raw/blobs/orders/2026/day1.csv"
    assert blob_name({"subject": subject}) == "orders/2026/day1.csv"
