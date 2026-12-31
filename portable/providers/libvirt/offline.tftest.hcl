mock_provider "libvirt" {

}

run "offline" {
  command = plan
  variables {

    vm = {
      name        = "fixture"
      cores       = 2
      memory_mb   = 2048
      size_gb     = 32
      endpoint    = "qemu:///system"
      pool        = "default"
      base_volume = "example.qcow2"
      network     = "default"
    }
  }
  assert {
    condition     = libvirt_volume.root.size == 34359738368 && libvirt_domain.guest.vcpu == 2
    error_message = "Unexpected guest configuration."
  }
}
