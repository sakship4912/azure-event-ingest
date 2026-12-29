terraform {
  required_version = ">= 1.5"
  backend "azurerm" {} # deploy.sh fills in where the state is kept
  required_providers {
    azurerm = { source = "hashicorp/azurerm", version = "~> 4.40" }
    random  = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

provider "azurerm" {
  features {}
}

variable "location" {
  type    = string
  default = "centralindia"
}

# Storage names are shared by everyone on Azure, so a random ending keeps them unique.
resource "random_string" "suffix" {
  length  = 6
  special = false
  upper   = false
}

resource "azurerm_resource_group" "main" {
  name     = "event-ingest-rg"
  location = var.location
}

# --- Data: raw files in, clean and rejected rows out ------------------------

resource "azurerm_storage_account" "data" {
  name                            = "ingestdata${random_string.suffix.result}"
  resource_group_name             = azurerm_resource_group.main.name
  location                        = azurerm_resource_group.main.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  allow_nested_items_to_be_public = false
}

resource "azurerm_storage_container" "data" {
  for_each           = toset(["raw", "clean", "rejected"])
  name               = each.key
  storage_account_id = azurerm_storage_account.data.id
}

resource "azurerm_storage_queue" "new_files" {
  name               = "new-files"
  storage_account_id = azurerm_storage_account.data.id
}

# --- Event: each new file in "raw" puts a message in the queue --------------

resource "azurerm_eventgrid_system_topic" "data" {
  name                = "event-ingest-files"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  source_resource_id  = azurerm_storage_account.data.id
  topic_type          = "Microsoft.Storage.StorageAccounts"
}

resource "azurerm_eventgrid_system_topic_event_subscription" "new_files" {
  name                 = "new-files"
  resource_group_name  = azurerm_resource_group.main.name
  system_topic         = azurerm_eventgrid_system_topic.data.name
  included_event_types = ["Microsoft.Storage.BlobCreated"]

  subject_filter {
    subject_begins_with = "/blobServices/default/containers/raw/"
  }
  storage_queue_endpoint {
    storage_account_id = azurerm_storage_account.data.id
    queue_name         = azurerm_storage_queue.new_files.name
  }
}

# --- Function ---------------------------------------------------------------

resource "azurerm_storage_account" "app" {
  name                            = "ingestapp${random_string.suffix.result}"
  resource_group_name             = azurerm_resource_group.main.name
  location                        = azurerm_resource_group.main.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  allow_nested_items_to_be_public = false
}

resource "azurerm_storage_container" "code" {
  name               = "code"
  storage_account_id = azurerm_storage_account.app.id
}

resource "azurerm_service_plan" "main" {
  name                = "event-ingest-plan"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  os_type             = "Linux"
  sku_name            = "FC1" # Flex Consumption: no cost while nothing runs
}

resource "azurerm_function_app_flex_consumption" "ingest" {
  name                = "event-ingest-${random_string.suffix.result}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  service_plan_id     = azurerm_service_plan.main.id

  storage_container_type      = "blobContainer"
  storage_container_endpoint  = "${azurerm_storage_account.app.primary_blob_endpoint}${azurerm_storage_container.code.name}"
  storage_authentication_type = "SystemAssignedIdentity"

  runtime_name           = "python"
  runtime_version        = "3.12"
  instance_memory_in_mb  = 2048
  maximum_instance_count = 40

  identity { type = "SystemAssigned" }

  site_config {
    application_insights_connection_string = azurerm_application_insights.main.connection_string
  }

  app_settings = {
    # An empty value makes the app sign in with its identity instead of a stored key.
    AzureWebJobsStorage              = ""
    AzureWebJobsStorage__accountName = azurerm_storage_account.app.name
    DataStorage__queueServiceUri     = azurerm_storage_account.data.primary_queue_endpoint
    DATA_BLOB_URL                    = azurerm_storage_account.data.primary_blob_endpoint
  }
}

# --- Permissions: the function reads raw and writes only clean and rejected -

locals {
  containers = { for name, c in azurerm_storage_container.data : name => c.id }
  roles = {
    read_raw       = ["Storage Blob Data Reader", local.containers["raw"]]
    write_clean    = ["Storage Blob Data Contributor", local.containers["clean"]]
    write_rejected = ["Storage Blob Data Contributor", local.containers["rejected"]]
    queue          = ["Storage Queue Data Contributor", azurerm_storage_account.data.id]
    app_storage    = ["Storage Blob Data Owner", azurerm_storage_account.app.id]
  }
}

resource "azurerm_role_assignment" "function" {
  for_each             = local.roles
  role_definition_name = each.value[0]
  scope                = each.value[1]
  principal_id         = azurerm_function_app_flex_consumption.ingest.identity[0].principal_id
}

# --- Monitoring -------------------------------------------------------------

resource "azurerm_log_analytics_workspace" "main" {
  name                = "event-ingest-logs"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  retention_in_days   = 30
  daily_quota_gb      = 0.1 # keeps logging inside the free monthly amount
}

resource "azurerm_application_insights" "main" {
  name                = "event-ingest-insights"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  workspace_id        = azurerm_log_analytics_workspace.main.id
  application_type    = "web"
}

resource "azurerm_monitor_metric_alert" "failures" {
  name                = "event-ingest-failures"
  resource_group_name = azurerm_resource_group.main.name
  scopes              = [azurerm_application_insights.main.id]
  description         = "A file could not be processed"
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT5M"

  criteria {
    metric_namespace = "microsoft.insights/components"
    metric_name      = "requests/failed"
    aggregation      = "Count"
    operator         = "GreaterThan"
    threshold        = 0
  }
}

output "function_app" { value = azurerm_function_app_flex_consumption.ingest.name }
output "data_account" { value = azurerm_storage_account.data.name }
output "resource_group" { value = azurerm_resource_group.main.name }
