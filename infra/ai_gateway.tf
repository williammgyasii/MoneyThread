# In front of Workers AI, for the dashboard and a rate limit. Its logs would keep every prompt, and the prompts hold
# his transaction names and notes, so they're off; the API's own `ai_call` lines count the calls.
# A search is 2 calls and a catch-up of 200 rows is 4, so 120 a minute only stops a loop gone wrong.
locals {
  ai_gateways = {
    moneythread       = "the deployed Worker"
    moneythread-local = "pywrangler dev on the laptop (dev and prod-copy)"
  }
}

resource "cloudflare_ai_gateway" "moneythread" {
  for_each = local.ai_gateways

  account_id                 = var.cloudflare_account_id
  id                         = each.key
  authentication             = true
  collect_logs               = false
  cache_ttl                  = 0
  cache_invalidate_on_update = false
  rate_limiting_interval     = 60
  rate_limiting_limit        = 120
  rate_limiting_technique    = "sliding"
}
