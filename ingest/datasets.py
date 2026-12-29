"""One entry per dataset. The first folder in the file's name picks the entry."""

from ingest.rules import Email, MaxDecimals, OneOf, PastDate, PositiveNumber, Required, Rule

DATASETS: dict[str, dict[str, list[Rule]]] = {
    "orders": {
        "order_id": [Required()],
        "customer_id": [Required()],
        "amount": [PositiveNumber()],
        "status": [OneOf("placed", "shipped", "cancelled")],
    },
    "customers": {
        "customer_id": [Required()],
        "email": [Email()],
        "signup_date": [PastDate()],
    },
    "payments": {
        "payment_id": [Required()],
        "order_id": [Required()],
        "amount": [PositiveNumber(), MaxDecimals(2)],
        "method": [OneOf("card", "upi", "netbanking")],
    },
}
