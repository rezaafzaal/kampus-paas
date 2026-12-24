# Load balancer cuma dibuat kalau node lebih dari 1.
resource "azurerm_lb" "main" {
  count = local.ha ? 1 : 0

  name                = "${var.prefix}-lb"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "Standard"
  tags                = local.tags

  frontend_ip_configuration {
    name                 = "public"
    public_ip_address_id = azurerm_public_ip.main.id
  }
}

resource "azurerm_lb_backend_address_pool" "nodes" {
  count = local.ha ? 1 : 0

  name            = "nodes"
  loadbalancer_id = azurerm_lb.main[0].id
}

resource "azurerm_network_interface_backend_address_pool_association" "node" {
  count = local.ha ? var.node_count : 0

  network_interface_id    = azurerm_network_interface.node[count.index].id
  ip_configuration_name   = "internal"
  backend_address_pool_id = azurerm_lb_backend_address_pool.nodes[0].id
}

locals {
  lb_ports = local.ha ? { http = 80, https = 443, kube-api = 6443 } : {}
}

resource "azurerm_lb_probe" "port" {
  for_each = local.lb_ports

  name                = each.key
  loadbalancer_id     = azurerm_lb.main[0].id
  protocol            = "Tcp"
  port                = each.value
  interval_in_seconds = 5
}

resource "azurerm_lb_rule" "port" {
  for_each = local.lb_ports

  name                           = each.key
  loadbalancer_id                = azurerm_lb.main[0].id
  frontend_ip_configuration_name = "public"
  protocol                       = "Tcp"
  frontend_port                  = each.value
  backend_port                   = each.value
  backend_address_pool_ids       = [azurerm_lb_backend_address_pool.nodes[0].id]
  probe_id                       = azurerm_lb_probe.port[each.key].id
  disable_outbound_snat          = true
}

# Node tidak punya IP publik sendiri, jadi keluar ke internet lewat LB.
resource "azurerm_lb_outbound_rule" "nodes" {
  count = local.ha ? 1 : 0

  name                    = "keluar"
  loadbalancer_id         = azurerm_lb.main[0].id
  protocol                = "All"
  backend_address_pool_id = azurerm_lb_backend_address_pool.nodes[0].id

  frontend_ip_configuration {
    name = "public"
  }
}

# SSH per node: port 2200 = node0, 2201 = node1, dst.
resource "azurerm_lb_nat_rule" "ssh" {
  count = local.ha ? var.node_count : 0

  name                           = "ssh-node${count.index}"
  resource_group_name            = azurerm_resource_group.main.name
  loadbalancer_id                = azurerm_lb.main[0].id
  frontend_ip_configuration_name = "public"
  protocol                       = "Tcp"
  frontend_port                  = 2200 + count.index
  backend_port                   = 22
}

resource "azurerm_network_interface_nat_rule_association" "ssh" {
  count = local.ha ? var.node_count : 0

  network_interface_id  = azurerm_network_interface.node[count.index].id
  ip_configuration_name = "internal"
  nat_rule_id           = azurerm_lb_nat_rule.ssh[count.index].id
}
