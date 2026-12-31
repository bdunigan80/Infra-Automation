mock_provider "vsphere" {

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
      host       = "host"
      user       = "example"
      guest_id   = "ubuntu64Guest"
      port_group = "LAN"
      datastore  = "datastore"
      iso        = "images/example.iso"
    }
  }
  assert {
    condition     = length(vsphere_virtual_machine.guest.cdrom) == 1
    error_message = "Unexpected guest configuration."
  }
}
