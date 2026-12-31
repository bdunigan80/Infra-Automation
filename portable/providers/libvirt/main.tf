resource "libvirt_volume" "root" {
  name             = "${var.vm.name}.qcow2"
  pool             = var.vm.pool
  base_volume_name = var.vm.base_volume
  base_volume_pool = var.vm.pool
  format           = "qcow2"
  size             = var.vm.size_gb * 1073741824
  lifecycle {
    prevent_destroy = true
  }
}

resource "libvirt_domain" "guest" {
  name      = var.vm.name
  vcpu      = var.vm.cores
  memory    = var.vm.memory_mb
  autostart = true
  running   = true
  network_interface {
    network_name = var.vm.network
  }
  disk {
    volume_id = libvirt_volume.root.id
  }
  lifecycle {
    prevent_destroy = true
  }
}
