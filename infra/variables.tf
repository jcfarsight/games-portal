variable "account_id" {
  description = "The AWS account this site lives in."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "An AWS account number has 12 digits."
  }
}

variable "region" {
  type    = string
  default = "ap-southeast-2"
}

variable "login_hash" {
  description = "SHA-256 of the login header, made by scripts/setup.mjs. The password itself is never stored."
  type        = string

  validation {
    condition     = can(regex("^[0-9a-f]{64}$", var.login_hash))
    error_message = "Run scripts/setup.mjs to make a login."
  }
}
