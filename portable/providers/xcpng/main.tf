data "xenorchestra_template" "image" {
  name_label = var.vm.template
}
data "xenorchestra_network" "lan" {
  name_label = var.vm.network
}
data "xenorchestra_sr" "storage" {
  name_label = var.vm.storage_repository
}
resource "xenorchestra_vm" "guest" {
  name_label = var.vm.name
  template   = data.xenorchestra_template.image.id
  cpus       = var.vm.cores
  memory_max = var.vm.memory_mb * 1048576
  network {
    network_id = data.xenorchestra_network.lan.id
  }
  disk {
    sr_id      = data.xenorchestra_sr.storage.id
    name_label = "${var.vm.name}-root"
    size       = var.vm.size_gb * 1073741824
  }
  lifecycle {
    prevent_destroy = true
  }
}
