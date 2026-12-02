# Модуль «сервер»: контейнер із повноцінною ОС Ubuntu (systemd + sshd), який
# у локальному середовищі відіграє роль віртуальної машини. Назовні публікуються
# лише порти з переліку firewall_rules — аналог Security Group / Firewall.

terraform {
  required_providers {
    docker = {
      source = "kreuzwerker/docker"
    }
  }
}

variable "name" {
  description = "Ім'я сервера (hostname)"
  type        = string
}

variable "image_context" {
  description = "Каталог із Dockerfile образу сервера"
  type        = string
}

variable "ubuntu_version" {
  description = "Версія Ubuntu для образу сервера"
  type        = string
}

variable "network_name" {
  description = "Мережа, до якої підключається сервер"
  type        = string
}

variable "private_ip" {
  description = "Статична приватна адреса сервера в підмережі"
  type        = string
}

variable "ssh_public_key" {
  description = "Публічний SSH-ключ користувача deploy"
  type        = string
}

variable "firewall_rules" {
  description = "Дозволені вхідні порти: службовий порт сервера -> порт на хості"
  type = list(object({
    description   = string
    server_port   = number
    external_port = number
    protocol      = optional(string, "tcp")
  }))
}

variable "bind_address" {
  description = "Адреса хоста, на якій публікуються дозволені порти"
  type        = string
}

variable "cpu_shares" {
  description = "Відносна вага CPU"
  type        = number
  default     = 1024
}

variable "memory_mb" {
  description = "Обмеження оперативної пам'яті, МБ (0 — без обмеження)"
  type        = number
  default     = 0
}

variable "labels" {
  description = "Мітки ресурсів"
  type        = map(string)
  default     = {}
}

resource "docker_image" "server" {
  name         = "${var.name}-os:${var.ubuntu_version}"
  keep_locally = true

  build {
    context = var.image_context
    build_args = {
      UBUNTU_VERSION = var.ubuntu_version
    }
  }

  triggers = {
    dockerfile_sha1 = filesha1("${var.image_context}/Dockerfile")
  }
}

# Диски сервера: дані Docker Engine переживають перестворення «віртуальної машини».
resource "docker_volume" "docker_data" {
  name = "${var.name}-docker-data"
}

resource "docker_volume" "containerd_data" {
  name = "${var.name}-containerd-data"
}

resource "docker_container" "server" {
  name     = var.name
  hostname = var.name
  image    = docker_image.server.image_id

  # systemd і вкладений Docker Engine потребують розширених прав — так само,
  # як гостьова ОС у гіпервізорі має повний контроль над власним ядром.
  privileged    = true
  cgroupns_mode = "host"
  restart       = "unless-stopped"
  stop_signal   = "SIGRTMIN+3"
  stop_timeout  = 30
  cpu_shares    = var.cpu_shares
  memory        = var.memory_mb
  memory_swap   = var.memory_mb # без додаткового swap понад ліміт пам'яті

  tmpfs = {
    "/run"      = ""
    "/run/lock" = ""
  }

  volumes {
    host_path      = "/sys/fs/cgroup"
    container_path = "/sys/fs/cgroup"
  }

  volumes {
    volume_name    = docker_volume.docker_data.name
    container_path = "/var/lib/docker"
  }

  volumes {
    volume_name    = docker_volume.containerd_data.name
    container_path = "/var/lib/containerd"
  }

  networks_advanced {
    name         = var.network_name
    ipv4_address = var.private_ip
  }

  # Принцип найменших привілеїв: публікуються лише явно дозволені порти.
  dynamic "ports" {
    for_each = var.firewall_rules
    content {
      internal = ports.value.server_port
      external = ports.value.external_port
      protocol = ports.value.protocol
      ip       = var.bind_address
    }
  }

  # Аналог cloud-init: публічний ключ адміністратора потрапляє на сервер під час створення.
  upload {
    file    = "/home/deploy/.ssh/authorized_keys"
    content = "${trimspace(var.ssh_public_key)}\n"
  }

  dynamic "labels" {
    for_each = var.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}

output "container_id" {
  description = "Ідентифікатор контейнера-сервера"
  value       = docker_container.server.id
}

output "private_ip" {
  description = "Приватна адреса сервера в підмережі"
  value       = docker_container.server.network_data[0].ip_address
}

output "published_ports" {
  description = "Опубліковані (дозволені) порти"
  value = [for r in var.firewall_rules : {
    description = r.description
    server_port = r.server_port
    endpoint    = "${var.bind_address}:${r.external_port}"
  }]
}
