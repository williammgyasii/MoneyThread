terraform {
  backend "s3" {
    bucket = "moneythread-terraform-state"
    key    = "infra/terraform.tfstate"
    region = "auto"

    endpoints = { s3 = "https://e23518956f08ff35812d9ab001a39880.r2.cloudflarestorage.com" }

    # R2 speaks the S3 API but is not AWS: skip the AWS-only checks.
    skip_credentials_validation = true
    skip_region_validation      = true
    skip_requesting_account_id  = true
    skip_metadata_api_check     = true
    skip_s3_checksum            = true
    use_path_style              = true
    use_lockfile                = true
  }
}
