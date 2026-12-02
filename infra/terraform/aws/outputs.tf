output "server_public_ip" {
  description = "Публічна IP-адреса сервера (вноситься до інвентарю Ansible)"
  value       = aws_eip.server.public_ip
}

output "server_private_ip" {
  description = "Приватна IP-адреса сервера у VPC"
  value       = aws_instance.server.private_ip
}

output "ssh_command" {
  description = "Команда підключення до сервера"
  value       = "ssh deploy@${aws_eip.server.public_ip}"
}

output "app_url" {
  description = "Адреса веб-застосунку після розгортання"
  value       = "http://${aws_eip.server.public_ip}"
}

output "ansible_inventory" {
  description = "Готовий рядок для infra/ansible/inventory/hosts.ini"
  value       = "docflow-prod-01 ansible_host=${aws_eip.server.public_ip} ansible_port=22"
}
