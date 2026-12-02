# Хмарний варіант середовища DocFlow (AWS, безкоштовний ліміт): та сама топологія,
# що й у ../local — приватна мережа, одна підмережа, firewall, один сервер.

locals {
  name_prefix = "${var.project}-${var.environment}"
}

data "aws_availability_zones" "available" {
  state = "available"
}

# Офіційний образ Ubuntu Server 24.04 LTS від Canonical.
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

# ---------------------------------------------------------------- Мережа
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = "${local.name_prefix}-vpc" }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = { Name = "${local.name_prefix}-igw" }
}

resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.public_subnet_cidr
  availability_zone = data.aws_availability_zones.available.names[0]

  tags = { Name = "${local.name_prefix}-public" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = { Name = "${local.name_prefix}-public-rt" }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

# ---------------------------------------------------------------- Firewall
# Найменші привілеї: SSH — лише з адрес адміністратора, веб — 80/443.
# Порти PostgreSQL (5432), Redis (6379), Prometheus/Grafana назовні не відкриваються.
resource "aws_security_group" "server" {
  name        = "${local.name_prefix}-server-sg"
  description = "DocFlow server: SSH from admins, HTTP/HTTPS from anywhere"
  vpc_id      = aws_vpc.main.id

  tags = { Name = "${local.name_prefix}-server-sg" }
}

resource "aws_vpc_security_group_ingress_rule" "ssh" {
  for_each = toset(var.admin_cidr_blocks)

  security_group_id = aws_security_group.server.id
  description       = "SSH from administrator"
  cidr_ipv4         = each.value
  ip_protocol       = "tcp"
  from_port         = 22
  to_port           = 22
}

resource "aws_vpc_security_group_ingress_rule" "web" {
  for_each = { http = 80, https = 443 }

  security_group_id = aws_security_group.server.id
  description       = "Public ${each.key}"
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = each.value
  to_port           = each.value
}

# Вихідний трафік обмежено портами HTTP/HTTPS (репозиторії пакетів, Container Registry,
# Telegram Bot API), DNS та NTP. Адреси призначення не фіксовані (CDN), тому діапазон
# 0.0.0.0/0 для цих портів — усвідомлено прийнятий ризик.
locals {
  egress_rules = {
    http  = { protocol = "tcp", port = 80 }
    https = { protocol = "tcp", port = 443 }
    dns   = { protocol = "udp", port = 53 }
    ntp   = { protocol = "udp", port = 123 }
  }
}

# trivy:ignore:AWS-0104
resource "aws_vpc_security_group_egress_rule" "outbound" {
  for_each = local.egress_rules

  security_group_id = aws_security_group.server.id
  description       = "Outbound ${each.key}"
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = each.value.protocol
  from_port         = each.value.port
  to_port           = each.value.port
}

# ---------------------------------------------------------------- Сервер
resource "aws_key_pair" "admin" {
  key_name   = "${local.name_prefix}-admin"
  public_key = var.ssh_public_key
}

resource "aws_instance" "server" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.server.id]
  key_name               = aws_key_pair.admin.key_name

  # Лише створення користувача для Ansible; усе інше налаштування — у плейбуках (ADR-0005).
  user_data = <<-EOT
    #cloud-config
    users:
      - name: deploy
        groups: [sudo]
        shell: /bin/bash
        sudo: "ALL=(ALL) NOPASSWD:ALL"
        ssh_authorized_keys:
          - ${var.ssh_public_key}
  EOT

  metadata_options {
    http_tokens   = "required" # лише IMDSv2
    http_endpoint = "enabled"
  }

  root_block_device {
    volume_type = "gp3"
    volume_size = var.root_volume_size_gb
    encrypted   = true
  }

  tags = { Name = "${local.name_prefix}-01" }

  lifecycle {
    ignore_changes = [ami, user_data]
  }
}

# Статична публічна адреса: не змінюється після зупинки/запуску інстансу.
resource "aws_eip" "server" {
  domain   = "vpc"
  instance = aws_instance.server.id

  tags = { Name = "${local.name_prefix}-eip" }

  depends_on = [aws_internet_gateway.main]
}
