mock_provider "vsphere" {
  mock_data "vsphere_virtual_machine" {
    defaults = {
      id        = "42000000-0000-0000-0000-000000000000"
      guest_id  = "ubuntu64Guest"
      firmware  = "bios"
      scsi_type = "pvscsi"
    }
  }
}

run "offline" {
  command = plan
  variables {
    credential = "synthetic"
    vm = {
      name       = "fixture"
      cores      = 2
      memory_mb  = 2048
      size_gb    = 32
      endpoint   = "example.invalid"
      datacenter = "dc"
      cluster    = "c"
      user       = "example"
      port_group = "LAN"
      datastore  = "datastore"
      template   = "image"
    }
  }
  assert {
    condition     = length(vsphere_virtual_machine.guest.clone) == 1
    error_message = "Unexpected guest configuration."
  }
}
