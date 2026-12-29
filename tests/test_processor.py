import pytest

from ingest.datasets import DATASETS
from ingest.processor import BadFile, Processor

HEADER = "order_id,customer_id,amount,status\n"
processor = Processor(DATASETS["orders"])


def test_good_row_is_kept_and_trimmed():
    result = processor.run(HEADER + "A1, C1 ,250.50,placed\n")
    assert result.good == [
        {"order_id": "A1", "customer_id": "C1", "amount": "250.50", "status": "placed"}
    ]
    assert result.rejected == []


@pytest.mark.parametrize(
    "row, reason",
    [
        (",C1,10,placed", "order_id is missing"),
        ("A1,C1,abc,placed", "amount is not a number"),
        ("A1,C1,-5,placed", "amount must be above zero"),
        ("A1,C1,nan,placed", "amount must be above zero"),
        ("A1,C1,10,lost", "status must be one of placed, shipped, cancelled"),
        ("A1,C1,10", "status must be one of placed, shipped, cancelled"),
    ],
)
def test_bad_row_is_rejected_with_a_reason(row, reason):
    result = processor.run(HEADER + row + "\n")
    assert result.good == []
    assert result.rejected[0]["reasons"] == [reason]
    assert result.rejected[0]["line"] == 2


def test_missing_column_rejects_the_whole_file():
    with pytest.raises(BadFile, match="amount, status"):
        processor.run("order_id,customer_id\nA1,C1\n")
