terraform {
  required_version = "= 1.14.6"
  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "= 0.127.0"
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

provider "proxmox" {
  api_token = var.credential
  endpoint  = var.vm.endpoint
  insecure  = false
}
