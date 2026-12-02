# Локальне середовище розгортання DocFlow (реалізація Deployment View з ЛР1).
#
#   мережа (аналог VPC/підмережі)  ->  сервер (аналог ВМ)  ->  інвентар Ansible
#
# Платформа віртуалізації — локальний Docker Engine; хмарний еквівалент тієї
# самої топології описано в ../aws.

locals {
  name_prefix = "${var.project}-${var.environment}"
  server_name = "${local.name_prefix}-01"
  private_ip  = cidrhost(var.subnet_cidr, var.server_host_number)

  labels = {
    "project"     = var.project
    "environment" = var.environment
    "managed-by"  = "terraform"
  }

  ssh_rule = one([for r in var.firewall_rules : r if r.server_port == 22])
  web_rule = one([for r in var.firewall_rules : r if r.server_port == 80])
}

module "network" {
  source = "../modules/docker-network"

  name        = "${local.name_prefix}-net"
  subnet_cidr = var.subnet_cidr
  labels      = local.labels
}

module "server" {
  source = "../modules/docker-server"

  name           = local.server_name
  image_context  = "${path.module}/server-image"
  ubuntu_version = var.ubuntu_version
  network_name   = module.network.name
  private_ip     = local.private_ip
  ssh_public_key = file(pathexpand(var.ssh_public_key_path))
  firewall_rules = var.firewall_rules
  bind_address   = var.bind_address
  memory_mb      = var.server_memory_mb
  labels         = local.labels
}

# Зв'язок Terraform -> Ansible: інвентар генерується з фактичних атрибутів
# створеного сервера, вручну адресу ніхто не переписує.
resource "local_file" "ansible_inventory" {
  filename        = "${path.module}/../../ansible/inventory/hosts.ini"
  file_permission = "0640"
  content = templatefile("${path.module}/inventory.ini.tftpl", {
    server_name      = local.server_name
    ssh_host         = var.bind_address
    ssh_port         = local.ssh_rule.external_port
    private_ip       = module.server.private_ip
    private_key_path = pathexpand(var.ssh_private_key_path)
    environment      = var.environment
    public_http_port = local.web_rule.external_port
  })
}
