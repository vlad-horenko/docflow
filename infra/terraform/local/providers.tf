terraform {
  required_version = ">= 1.9.0"

  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.6"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }

  # Локальне середовище: стан зберігається у файлі terraform.tfstate поруч
  # (файл занесено до .gitignore). Для хмарного середовища використовується
  # віддалений backend із блокуванням — див. ../aws/backend.tf.example та ADR-0005.
}

provider "docker" {
  host = var.docker_host
}
