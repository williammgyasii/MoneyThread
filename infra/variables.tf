variable "cloudflare_account_id" {
  type = string
}

variable "neon_org_id" {
  type = string
}

variable "app_hostname" {
  type = string
}

variable "owner_email" {
  description = "Whose accounts the app shows. Cloudflare Access lets in this person and shared_emails."
  type        = string
}

# From the SHARED_EMAILS secret, never terraform.tfvars: this repo is public. No default, so a plan without it
# stops instead of quietly shutting someone out.
variable "shared_emails" {
  description = "Who else signs in to the owner's accounts, separated by commas."
  type        = string
  sensitive   = true
}
