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
  resource_group_name     = azurerm_resource_group.rg.name
  location                = azurerm_resource_group.rg.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  # Required for Event Grid BlobCreated events to be usable by ADF triggers
  is_hns_enabled = false
}

resource "azurerm_storage_container" "landing" {
  name                  = "landing"
  storage_account_name = azurerm_storage_account.landing.name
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

# Event Grid System Topic on the storage account -- this is what ADF's
# BlobEventsTrigger subscribes to under the hood.
resource "azurerm_eventgrid_system_topic" "storage_events" {
  name                   = "evgt-snowengineer-${var.environment}"
  resource_group_name    = azurerm_resource_group.rg.name
  location               = azurerm_resource_group.rg.location
  source_arm_resource_id = azurerm_storage_account.landing.id
  topic_type              = "Microsoft.Storage.StorageAccounts"
}

variable "environment" {
  default = "dev"
}

variable "location" {
  default = "eastus"
}

output "storage_account_name" {
  value = azurerm_storage_account.landing.name
}

output "data_factory_name" {
  value = azurerm_data_factory.adf.name
}
