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
  include    = [{ email = { email = var.owner_email } }]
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
  ]
}
