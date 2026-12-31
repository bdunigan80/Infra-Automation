terraform {
  required_version = "= 1.14.6"
  required_providers {
    xenorchestra = {
      source  = "vatesfr/xenorchestra"
      version = "= 0.42.0"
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

provider "xenorchestra" {
  token    = var.credential
  url      = var.vm.endpoint
  insecure = false
}
