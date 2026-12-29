# Azure event ingest

A CSV file lands in Azure Blob Storage. An event starts a function that checks every row, saves the good rows as JSON and keeps the rejected ones with the reason. Terraform creates everything.

```mermaid
flowchart LR
  A[CSV in raw] -->|Event Grid| Q[Queue]
  Q --> B[Azure Function: check rows]
  B --> C[clean]
  B --> D[rejected, with reasons]
  Q -->|fails 5 times| E[Poison queue]
  B -.-> F[Application Insights and failure alert]
```

- **Add a dataset:** one entry in `ingest/datasets.py`. Orders, customers and payments are there now.
- **Add a check:** one small class in `ingest/rules.py`.
- **Safe to re-run:** a file replaces its own output, so rows are never duplicated.
- **No stored keys in the function:** it signs in with its own identity, can only read `raw`, and can only write `clean` and `rejected`.
- **Checks on every push:** lint, tests and Terraform validation in GitHub Actions.

## Run the tests

```
pip install -r requirements-dev.txt
ruff check .
python -m pytest
```

## Deploy

In [Azure Cloud Shell](https://shell.azure.com) (Bash), from this folder:

```
bash deploy.sh
```

Then upload a file and look at the result. `terraform -chdir=infra output` prints the account name.

```
az storage blob upload --auth-mode key --account-name ACCOUNT -c raw -n orders/day1.csv -f samples/orders.csv
az storage blob download --auth-mode key --account-name ACCOUNT -c rejected -n orders/day1.csv.jsonl
```

To remove everything: `terraform -chdir=infra destroy`, then `az group delete -n event-ingest-state-rg`.
