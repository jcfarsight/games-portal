terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }

  # The bucket's name is in backend.hcl, which scripts/setup.mjs writes.
  backend "s3" {}
}

provider "aws" {
  region = var.region

  # Stops a release that would go to the wrong AWS account.
  allowed_account_ids = [var.account_id]

  default_tags {
    tags = { Project = "games-portal" }
  }
}
