#!/usr/bin/env bash
# Creates or updates everything on Azure, then uploads the function code.
# Run it in Azure Cloud Shell (Bash), or anywhere that az and terraform are signed in.
set -euo pipefail
cd "$(dirname "$0")"

ARM_SUBSCRIPTION_ID=$(az account show --query id -o tsv)
export ARM_SUBSCRIPTION_ID
# First run only: switch on the Azure services used here. This can take several minutes.
SERVICES="Storage EventGrid Web Insights OperationalInsights AlertsManagement"
for name in $SERVICES; do az provider register --namespace "Microsoft.$name"; done
for name in $SERVICES; do az provider register --namespace "Microsoft.$name" --wait; done

# Terraform's record of what it created lives in its own storage account.
STATE_GROUP=event-ingest-state-rg
STATE_ACCOUNT=ingesttf$(echo -n "$ARM_SUBSCRIPTION_ID" | sha256sum | cut -c1-12)
if ! az storage account show -g "$STATE_GROUP" -n "$STATE_ACCOUNT" --output none 2>/dev/null; then
  az group create -n "$STATE_GROUP" -l centralindia --output none
  az storage account create -g "$STATE_GROUP" -n "$STATE_ACCOUNT" -l centralindia \
    --sku Standard_LRS --allow-blob-public-access false --output none
fi
az storage container create --account-name "$STATE_ACCOUNT" -n tfstate --auth-mode key \
  --output none 2>/dev/null

terraform -chdir=infra init -input=false -reconfigure \
  -backend-config="resource_group_name=$STATE_GROUP" \
  -backend-config="storage_account_name=$STATE_ACCOUNT" \
  -backend-config="container_name=tfstate" \
  -backend-config="key=event-ingest.tfstate"
terraform -chdir=infra apply -input=false "$@"

rm -f app.zip
zip -qr app.zip function_app.py host.json requirements.txt ingest -x '*__pycache__*'
az functionapp deployment source config-zip --build-remote true --src app.zip \
  -g "$(terraform -chdir=infra output -raw resource_group)" \
  -n "$(terraform -chdir=infra output -raw function_app)" --output none
echo "Deployed."
