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
