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
  description = "The only person Cloudflare Access lets into the app."
  type        = string
}
