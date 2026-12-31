terraform {
  required_version = "= 1.14.6"
  required_providers {
    vsphere = {
      source  = "vmware/vsphere"
      version = "= 2.18.0"
    }
  }
}

variable "vm" {
  type = any
}

variable "credential" {
  type      = string
  sensitive = true
  ephemeral = true
}

provider "vsphere" {
  password             = var.credential
  user                 = var.vm.user
  vsphere_server       = var.vm.endpoint
  allow_unverified_ssl = false
}
