data "vsphere_datacenter" "dc" {
  name = var.vm.datacenter
}
data "vsphere_datastore" "storage" {
  name          = var.vm.datastore
  datacenter_id = data.vsphere_datacenter.dc.id
}
data "vsphere_network" "lan" {
  name          = var.vm.port_group
  datacenter_id = data.vsphere_datacenter.dc.id
}
data "vsphere_compute_cluster" "cluster" {
  name          = var.vm.cluster
  datacenter_id = data.vsphere_datacenter.dc.id
}
data "vsphere_virtual_machine" "image" {
  name          = var.vm.template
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
  resource_pool_id = data.vsphere_compute_cluster.cluster.resource_pool_id
  guest_id         = data.vsphere_virtual_machine.image.guest_id
  scsi_type        = data.vsphere_virtual_machine.image.scsi_type
  firmware         = data.vsphere_virtual_machine.image.firmware
  clone {
    template_uuid = data.vsphere_virtual_machine.image.id
  }
  lifecycle {
    prevent_destroy = true
  }
}
