terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.90"
    }
  }
}

provider "azurerm" {
  features {}
}

resource "azurerm_resource_group" "rg" {
  name     = "rg-snowengineer-${var.environment}"
  location = var.location
}

resource "azurerm_storage_account" "landing" {
  name                     = "stsnoweng${var.environment}"
  resource_group_name      = azurerm_resource_group.rg.name
  location                 = azurerm_resource_group.rg.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  # Required for Event Grid BlobCreated events to be usable by ADF triggers
  is_hns_enabled = false
}

resource "azurerm_storage_container" "landing" {
  name                  = "landing"
  storage_account_name  = azurerm_storage_account.landing.name
  container_access_type = "private"
}

resource "azurerm_data_factory" "adf" {
  name                = "adf-snowengineer-${var.environment}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name

  identity {
    type = "SystemAssigned"
  }
}

# Grant ADF's managed identity read access to the landing container
resource "azurerm_role_assignment" "adf_blob_reader" {
  scope                = azurerm_storage_account.landing.id
  role_definition_name = "Storage Blob Data Reader"
  principal_id         = azurerm_data_factory.adf.identity[0].principal_id
}

# Key Vault backing the two secrets LS_KeyVault/LS_Snowflake reference in
# linked_services_and_datasets.json (blob-conn-string, snowflake-loader-password).
data "azurerm_client_config" "current" {}

resource "azurerm_key_vault" "kv" {
  name                = "kv-snoweng-${var.environment}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  tenant_id           = data.azurerm_client_config.current.tenant_id
  sku_name            = "standard"
}

# Deployer needs to manage secrets; ADF's managed identity only needs to read them.
resource "azurerm_key_vault_access_policy" "deployer" {
  key_vault_id       = azurerm_key_vault.kv.id
  tenant_id          = data.azurerm_client_config.current.tenant_id
  object_id          = data.azurerm_client_config.current.object_id
  secret_permissions = ["Get", "Set", "List", "Delete", "Purge"]
}

resource "azurerm_key_vault_access_policy" "adf" {
  key_vault_id       = azurerm_key_vault.kv.id
  tenant_id          = data.azurerm_client_config.current.tenant_id
  object_id          = azurerm_data_factory.adf.identity[0].principal_id
  secret_permissions = ["Get"]
}

resource "azurerm_key_vault_secret" "blob_conn_string" {
  name         = "blob-conn-string"
  value        = azurerm_storage_account.landing.primary_connection_string
  key_vault_id = azurerm_key_vault.kv.id
  depends_on   = [azurerm_key_vault_access_policy.deployer]
}

# Set via `terraform apply -var="snowflake_loader_password=..."` -- must match
# the password set for ADF_LOADER_SVC in sql/01_setup_azure_integration_and_stage.sql.
resource "azurerm_key_vault_secret" "snowflake_loader_password" {
  name         = "snowflake-loader-password"
  value        = var.snowflake_loader_password
  key_vault_id = azurerm_key_vault.kv.id
  depends_on   = [azurerm_key_vault_access_policy.deployer]
}

# Event Grid System Topic on the storage account -- this is what ADF's
# BlobEventsTrigger subscribes to under the hood.
resource "azurerm_eventgrid_system_topic" "storage_events" {
  name                   = "evgt-snowengineer-${var.environment}"
  resource_group_name    = azurerm_resource_group.rg.name
  location               = azurerm_resource_group.rg.location
  source_arm_resource_id = azurerm_storage_account.landing.id
  topic_type             = "Microsoft.Storage.StorageAccounts"
}

variable "environment" {
  default = "dev"
}

variable "location" {
  default = "eastus"
}

variable "snowflake_loader_password" {
  description = "Password for the ADF_LOADER_SVC Snowflake user (see sql/01_setup_azure_integration_and_stage.sql). Pass via -var, never commit a default."
  type        = string
  sensitive   = true
}

output "storage_account_name" {
  value = azurerm_storage_account.landing.name
}

output "data_factory_name" {
  value = azurerm_data_factory.adf.name
}

output "key_vault_uri" {
  value = azurerm_key_vault.kv.vault_uri
}
