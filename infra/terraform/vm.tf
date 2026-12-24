locals {
  ha = var.node_count > 1
}

# Satu IP publik saja. Kalau 1 node, nempel langsung ke VM.
# Kalau 3 node, dipakai load balancer (lb.tf).
resource "azurerm_public_ip" "main" {
  name                = "${var.prefix}-ip"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  allocation_method   = "Static"
  sku                 = "Standard"
  tags                = local.tags
}

resource "azurerm_availability_set" "nodes" {
  count = local.ha ? 1 : 0

  name                = "${var.prefix}-avset"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
}

resource "azurerm_network_interface" "node" {
  count = var.node_count

  name                = "${var.prefix}-node${count.index}-nic"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags

  ip_configuration {
    name                          = "internal"
    subnet_id                     = azurerm_subnet.nodes.id
    private_ip_address_allocation = "Static"
    private_ip_address            = cidrhost(azurerm_subnet.nodes.address_prefixes[0], 10 + count.index)
    public_ip_address_id          = local.ha ? null : azurerm_public_ip.main.id
  }
}

resource "azurerm_linux_virtual_machine" "node" {
  count = var.node_count

  name                  = "${var.prefix}-node${count.index}"
  resource_group_name   = azurerm_resource_group.main.name
  location              = azurerm_resource_group.main.location
  size                  = var.vm_size
  availability_set_id   = local.ha ? azurerm_availability_set.nodes[0].id : null
  admin_username        = var.admin_username
  network_interface_ids = [azurerm_network_interface.node[count.index].id]
  tags                  = local.tags

  admin_ssh_key {
    username   = var.admin_username
    public_key = file(pathexpand(var.ssh_public_key))
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "StandardSSD_LRS"
    disk_size_gb         = 32
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "ubuntu-24_04-lts"
    sku       = "server"
    version   = "latest"
  }
}
