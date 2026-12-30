resource "cloudflare_zero_trust_access_identity_provider" "email_code" {
  account_id = var.cloudflare_account_id
  name       = "Email code"
  type       = "onetimepin"
  config     = {}
}

resource "cloudflare_zero_trust_access_policy" "owner" {
  account_id = var.cloudflare_account_id
  name       = "MoneyThread owner"
  decision   = "allow"
  include = [
    for email in concat([var.owner_email], [for shared in split(",", var.shared_emails) : trimspace(shared) if trimspace(shared) != ""]) :
    { email = { email = email } }
  ]
}

resource "cloudflare_zero_trust_access_service_token" "smoke_check" {
  account_id = var.cloudflare_account_id
  name       = "moneythread-smoke-check"
  duration   = "8760h"
}

resource "cloudflare_zero_trust_access_policy" "smoke_check" {
  account_id = var.cloudflare_account_id
  name       = "MoneyThread smoke check"
  decision   = "non_identity"
  include    = [{ service_token = { token_id = cloudflare_zero_trust_access_service_token.smoke_check.id } }]
}

# Plaid can't sign in, so its webhook address skips Access. The more specific path wins over the
# app's (Cloudflare "Application paths"); the Worker refuses anything without Plaid's signature.
resource "cloudflare_zero_trust_access_policy" "plaid_webhook" {
  account_id = var.cloudflare_account_id
  name       = "Plaid webhooks"
  decision   = "bypass"
  include    = [{ everyone = {} }]
}

resource "cloudflare_zero_trust_access_application" "plaid_webhook" {
  account_id = var.cloudflare_account_id
  name       = "MoneyThread Plaid webhooks"
  type       = "self_hosted"
  domain     = "${var.app_hostname}/api/plaid/webhook"

  policies = [
    { id = cloudflare_zero_trust_access_policy.plaid_webhook.id, precedence = 1 },
  ]
}

resource "cloudflare_zero_trust_access_application" "moneythread" {
  account_id                = var.cloudflare_account_id
  name                      = "MoneyThread"
  type                      = "self_hosted"
  domain                    = var.app_hostname
  session_duration          = "720h"
  allowed_idps              = [cloudflare_zero_trust_access_identity_provider.email_code.id]
  auto_redirect_to_identity = true

  policies = [
    { id = cloudflare_zero_trust_access_policy.owner.id, precedence = 1 },
    { id = cloudflare_zero_trust_access_policy.smoke_check.id, precedence = 2 },
  ]
}
