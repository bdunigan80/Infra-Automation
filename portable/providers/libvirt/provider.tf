terraform {
  required_version = "= 1.14.6"
  required_providers {
    libvirt = {
      source  = "dmacvicar/libvirt"
      version = "= 0.8.3"
    }
  }
}

variable "vm" {
  type = any
}

provider "libvirt" {
  uri = var.vm.endpoint
}
