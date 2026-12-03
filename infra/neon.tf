resource "neon_project" "moneythread" {
  name                      = "moneythread"
  org_id                    = var.neon_org_id
  region_id                 = "aws-us-east-1"
  pg_version                = 17
  history_retention_seconds = 21600

  branch {
    name          = "main"
    database_name = "moneythread"
    role_name     = "moneythread"
  }
}

resource "neon_branch" "dev" {
  project_id = neon_project.moneythread.id
  parent_id  = neon_project.moneythread.default_branch_id
  name       = "dev"
}

resource "neon_endpoint" "dev" {
  project_id = neon_project.moneythread.id
  branch_id  = neon_branch.dev.id
  type       = "read_write"
}
