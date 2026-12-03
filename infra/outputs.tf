output "hyperdrive_id" {
  value = cloudflare_hyperdrive_config.moneythread.id
}

output "smoke_check_client_id" {
  value = cloudflare_zero_trust_access_service_token.smoke_check.client_id
}

output "smoke_check_client_secret" {
  value     = cloudflare_zero_trust_access_service_token.smoke_check.client_secret
  sensitive = true
}

output "hyperdrive_dev_id" {
  value = cloudflare_hyperdrive_config.moneythread_dev.id
}

output "neon_project_id" {
  value = neon_project.moneythread.id
}

output "database_url" {
  value = format(
    "postgresql://%s:%s@%s/%s?sslmode=require",
    neon_project.moneythread.database_user,
    neon_project.moneythread.database_password,
    neon_project.moneythread.database_host,
    neon_project.moneythread.database_name,
  )
  sensitive = true
}

output "dev_database_url" {
  value = format(
    "postgresql://%s:%s@%s/%s?sslmode=require",
    neon_project.moneythread.database_user,
    neon_project.moneythread.database_password,
    neon_endpoint.dev.host,
    neon_project.moneythread.database_name,
  )
  sensitive = true
}