variable "docker_host" {
  description = "Адреса Docker Engine, що відіграє роль платформи віртуалізації"
  type        = string
  default     = "unix:///var/run/docker.sock"
}

variable "project" {
  description = "Назва проєкту (префікс імен ресурсів)"
  type        = string
  default     = "docflow"
}

variable "environment" {
  description = "Назва середовища"
  type        = string
  default     = "prod"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment має бути одним із: dev, staging, prod."
  }
}

variable "subnet_cidr" {
  description = "Адресний простір приватної мережі (аналог VPC/підмережі)"
  type        = string
  default     = "10.20.0.0/24"
}

variable "server_host_number" {
  description = "Номер хоста сервера в підмережі (10 => 10.20.0.10)"
  type        = number
  default     = 10
}

variable "ubuntu_version" {
  description = "Версія Ubuntu Server"
  type        = string
  default     = "24.04"
}

variable "ssh_public_key_path" {
  description = "Шлях до публічного SSH-ключа адміністратора"
  type        = string
}

variable "ssh_private_key_path" {
  description = "Шлях до приватного SSH-ключа (лише для генерації інвентарю Ansible; сам ключ у стан не потрапляє)"
  type        = string
}

variable "bind_address" {
  description = "Адреса хоста, на якій публікуються дозволені порти сервера"
  type        = string
  default     = "127.0.0.1"
}

variable "firewall_rules" {
  description = "Правила вхідного трафіку (найменші привілеї): лише SSH та веб"
  type = list(object({
    description   = string
    server_port   = number
    external_port = number
    protocol      = optional(string, "tcp")
  }))
  default = [
    { description = "SSH (адміністрування, Ansible)", server_port = 22, external_port = 2222 },
    { description = "HTTP (веб-застосунок)", server_port = 80, external_port = 8088 },
    { description = "HTTPS (веб-застосунок)", server_port = 443, external_port = 8443 },
  ]

  validation {
    condition     = alltrue([for r in var.firewall_rules : contains([22, 80, 443], r.server_port)])
    error_message = "Дозволено відкривати лише порти 22, 80 та 443; порти БД і внутрішніх сервісів назовні не публікуються."
  }
}

variable "server_memory_mb" {
  description = "Обмеження оперативної пам'яті сервера, МБ (0 — без обмеження)"
  type        = number
  default     = 4096
}
