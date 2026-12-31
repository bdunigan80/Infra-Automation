mock_provider "xenorchestra" {

}

run "offline" {
  command = plan
  variables {
    credential = "synthetic"
    vm = {
      name               = "fixture"
      cores              = 2
      memory_mb          = 2048
      size_gb            = 32
      endpoint           = "wss://example.invalid"
      template           = "image"
      network            = "network"
      storage_repository = "sr"
    }
  }
  assert {
    condition     = xenorchestra_vm.guest.memory_max == 2147483648
    error_message = "Unexpected guest configuration."
  }
}
