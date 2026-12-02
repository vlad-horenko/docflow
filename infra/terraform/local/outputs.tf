output "server_name" {
  description = "Ім'я створеного сервера"
  value       = local.server_name
}

output "server_private_ip" {
  description = "Приватна IP-адреса сервера в підмережі"
  value       = module.server.private_ip
}

output "server_public_endpoint" {
  description = "Адреса та порт для SSH-підключення (аналог публічної IP-адреси ВМ)"
  value       = "${var.bind_address}:${local.ssh_rule.external_port}"
}

output "ssh_command" {
  description = "Команда підключення до сервера"
  value       = "ssh -i ${var.ssh_private_key_path} -p ${local.ssh_rule.external_port} deploy@${var.bind_address}"
}

output "app_url" {
  description = "Адреса веб-застосунку після розгортання"
  value       = "http://${var.bind_address}:${local.web_rule.external_port}"
}

output "firewall_rules" {
  description = "Відкриті вхідні порти"
  value       = module.server.published_ports
}

output "ansible_inventory_file" {
  description = "Шлях до згенерованого інвентарю Ansible"
  value       = local_file.ansible_inventory.filename
}
