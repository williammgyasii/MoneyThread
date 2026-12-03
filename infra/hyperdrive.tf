resource "cloudflare_hyperdrive_config" "moneythread" {
  account_id = var.cloudflare_account_id
  name       = "moneythread"

  origin = {
    scheme   = "postgres"
    host     = neon_project.moneythread.database_host
    port     = 5432
    database = neon_project.moneythread.database_name
    user     = neon_project.moneythread.database_user
    password = neon_project.moneythread.database_password
  }

  caching = {
    disabled = true
  }
}

resource "cloudflare_hyperdrive_config" "moneythread_dev" {
  account_id = var.cloudflare_account_id
  name       = "moneythread-dev"

  origin = {
    scheme   = "postgres"
    host     = neon_endpoint.dev.host
    port     = 5432
    database = neon_project.moneythread.database_name
    user     = neon_project.moneythread.database_user
    password = neon_project.moneythread.database_password
  }

  caching = {
    disabled = true
  }
}
