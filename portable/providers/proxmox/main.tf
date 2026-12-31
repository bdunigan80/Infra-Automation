data "proxmox_virtual_environment_nodes" "cluster" {}

locals {
  nodes = data.proxmox_virtual_environment_nodes.cluster
  # Sort ascending by CPU load, then by descending free memory.
  eligible = {
    for i, name in local.nodes.names :
    format("%06d-%020d-%s", floor(local.nodes.cpu_utilization[i] * 10000), 999999999999999999 - local.nodes.memory_available[i], name) => name
    if local.nodes.online[i] && local.nodes.memory_available[i] >= var.vm.memory_mb * 1048576 && local.nodes.cpu_count[i] >= var.vm.cores
  }
}

resource "terraform_data" "placement" {
  input = var.vm.node == "automatic" ? try(values(local.eligible)[0], null) : var.vm.node
  lifecycle {
    ignore_changes = [input]
    precondition {
      condition     = var.vm.node == "automatic" ? length(local.eligible) > 0 : contains(local.nodes.names, var.vm.node)
      error_message = "No eligible Proxmox node. Check CPU, memory and node visibility."
    }
    postcondition {
      condition     = var.vm.node == "automatic" || self.input == var.vm.node
      error_message = "Changing pinned placement requires explicit migration."
    }
  }
}

resource "proxmox_virtual_environment_vm" "guest" {
  name      = var.vm.name
  node_name = terraform_data.placement.input
  started   = true
  clone {
    vm_id        = var.vm.template_id
    node_name    = var.vm.template_node
    full         = true
    datastore_id = var.vm.datastore_id
  }
  cpu {
    cores = var.vm.cores
  }
  memory {
    dedicated = var.vm.memory_mb
  }
  disk {
    interface    = "scsi0"
    datastore_id = var.vm.datastore_id
    size         = var.vm.size_gb
  }
  network_device {
    bridge = var.vm.network_bridge
  }
  lifecycle {
    prevent_destroy = true
  }
}
