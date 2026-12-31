data "vsphere_datacenter" "dc" {
  name = "ha-datacenter"
}
data "vsphere_datastore" "storage" {
  name          = var.vm.datastore
  datacenter_id = data.vsphere_datacenter.dc.id
}
data "vsphere_network" "lan" {
  name          = var.vm.port_group
  datacenter_id = data.vsphere_datacenter.dc.id
}
data "vsphere_host" "host" {
  name          = var.vm.host
  datacenter_id = data.vsphere_datacenter.dc.id
}
resource "vsphere_virtual_machine" "guest" {
  name                       = var.vm.name
  datastore_id               = data.vsphere_datastore.storage.id
  num_cpus                   = var.vm.cores
  memory                     = var.vm.memory_mb
  wait_for_guest_net_timeout = 0
  wait_for_guest_ip_timeout  = 0
  network_interface {
    network_id   = data.vsphere_network.lan.id
    adapter_type = "vmxnet3"
  }
  disk {
    label            = "disk0"
    size             = var.vm.size_gb
    thin_provisioned = true
  }
  resource_pool_id = data.vsphere_host.host.resource_pool_id
  host_system_id   = data.vsphere_host.host.id
  guest_id         = var.vm.guest_id
  scsi_type        = "lsilogic"
  cdrom {
    datastore_id = data.vsphere_datastore.storage.id
    path         = var.vm.iso
  }
  lifecycle {
    prevent_destroy = true
  }
}
