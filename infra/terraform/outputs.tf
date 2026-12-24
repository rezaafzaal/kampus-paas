output "public_ip" {
  description = "Arahkan *.domain ke IP ini"
  value       = azurerm_public_ip.main.ip_address
}

# terraform output -raw inventory > ../ansible/inventory.yml
output "inventory" {
  description = "Inventory untuk Ansible"
  value = yamlencode({
    k3s = {
      hosts = {
        for i, vm in azurerm_linux_virtual_machine.node : vm.name => {
          ansible_host = azurerm_public_ip.main.ip_address
          ansible_port = local.ha ? 2200 + i : 22
          private_ip   = vm.private_ip_address
        }
      }
      vars = {
        ansible_user = var.admin_username
        public_ip    = azurerm_public_ip.main.ip_address
      }
    }
  })
}
