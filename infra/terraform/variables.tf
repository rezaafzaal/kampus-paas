variable "subscription_id" {
  type        = string
  description = "ID langganan Azure (az account show --query id)"
}

variable "location" {
  type        = string
  description = "Region Azure. Langganan mahasiswa cuma boleh pakai region tertentu"
  default     = "southeastasia"
}

variable "prefix" {
  type        = string
  description = "Awalan nama semua resource"
  default     = "kampus"
}

variable "admin_cidr" {
  type        = string
  description = "IP yang boleh SSH dan akses Kubernetes API, contoh 180.1.2.3/32"

  validation {
    condition     = can(cidrhost(var.admin_cidr, 0)) && !endswith(var.admin_cidr, "/0")
    error_message = "Isi dengan CIDR yang benar, dan jangan dibuka untuk semua orang (/0)."
  }
}

variable "admin_username" {
  type        = string
  description = "User untuk SSH"
  default     = "azureuser"
}

variable "ssh_public_key" {
  type        = string
  description = "Lokasi public key SSH"
  default     = "~/.ssh/id_ed25519.pub"
}

variable "node_count" {
  type        = number
  description = "Jumlah node. 1 untuk harian, 3 untuk uji node mati"
  default     = 1

  validation {
    condition     = contains([1, 3, 5], var.node_count)
    error_message = "etcd butuh jumlah ganjil: 1, 3, atau 5."
  }
}

variable "vm_size" {
  type        = string
  description = "Ukuran VM. k3s server butuh minimal 2 vCPU dan 2 GB RAM"
  default     = "Standard_B2als_v2"
}
