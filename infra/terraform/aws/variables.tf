variable "aws_region" {
  description = "Регіон AWS"
  type        = string
  default     = "eu-central-1"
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
}

variable "vpc_cidr" {
  description = "Адресний простір VPC"
  type        = string
  default     = "10.20.0.0/16"
}

variable "public_subnet_cidr" {
  description = "Адресний простір публічної підмережі"
  type        = string
  default     = "10.20.1.0/24"
}

variable "instance_type" {
  description = "Тип інстансу EC2 (t3.micro входить до безкоштовного ліміту)"
  type        = string
  default     = "t3.micro"
}

variable "root_volume_size_gb" {
  description = "Розмір кореневого диска, ГБ"
  type        = number
  default     = 20
}

variable "ssh_public_key" {
  description = "Вміст публічного SSH-ключа адміністратора"
  type        = string
}

variable "admin_cidr_blocks" {
  description = "Адреси, з яких дозволено SSH (рекомендовано лише власна IP/32)"
  type        = list(string)

  validation {
    condition     = length(var.admin_cidr_blocks) > 0 && !contains(var.admin_cidr_blocks, "0.0.0.0/0")
    error_message = "SSH не можна відкривати для всього інтернету: вкажіть конкретні адреси (наприклад, 203.0.113.10/32)."
  }
}
