# Модуль «мережа»: ізольований сегмент із заданим адресним простором —
# локальний аналог VPC + підмережі хмарного провайдера.

terraform {
  required_providers {
    docker = {
      source = "kreuzwerker/docker"
    }
  }
}

variable "name" {
  description = "Назва мережі"
  type        = string
}

variable "subnet_cidr" {
  description = "Адресний простір підмережі (CIDR)"
  type        = string

  validation {
    condition     = can(cidrhost(var.subnet_cidr, 1))
    error_message = "subnet_cidr має бути коректним CIDR, наприклад 10.20.0.0/24."
  }
}

variable "labels" {
  description = "Мітки ресурсу"
  type        = map(string)
  default     = {}
}

resource "docker_network" "this" {
  name   = var.name
  driver = "bridge"

  ipam_config {
    subnet  = var.subnet_cidr
    gateway = cidrhost(var.subnet_cidr, 1)
  }

  dynamic "labels" {
    for_each = var.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}

output "id" {
  description = "Ідентифікатор мережі"
  value       = docker_network.this.id
}

output "name" {
  description = "Назва мережі"
  value       = docker_network.this.name
}

output "gateway" {
  description = "Адреса шлюзу"
  value       = cidrhost(var.subnet_cidr, 1)
}
