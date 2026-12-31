mock_provider "proxmox" {
  mock_data "proxmox_virtual_environment_nodes" {
    defaults = {
      names            = ["pve", "pve2", "down"]
      online           = [true, true, false]
      cpu_utilization  = [0.5, 0.2, 0.1]
      memory_available = [8589934592, 8589934592, 8589934592]
      cpu_count        = [8, 8, 8]
    }
  }
}

run "offline" {
  command = plan
  variables {
    credential = "synthetic"
    vm = {
      name           = "fixture"
      cores          = 2
      memory_mb      = 2048
      size_gb        = 32
      endpoint       = "https://example.invalid:8006"
      node           = "automatic"
      template_id    = 9010
      template_node  = "pve"
      datastore_id   = "store"
      network_bridge = "vmbr0"
    }
  }
  assert {
    condition     = terraform_data.placement.input == "pve2" && proxmox_virtual_environment_vm.guest.node_name == "pve2"
    error_message = "Unexpected guest configuration."
  }
}
