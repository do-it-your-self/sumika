terraform {
  required_version = ">= 1.15"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

provider "aws" {
  profile = var.aws_profile
  region  = var.aws_region

  # 違う AWS アカウントに作る事故を防ぐ
  allowed_account_ids = [var.aws_account_id]

  default_tags {
    tags = {
      Project   = "sumika"
      ManagedBy = "terraform"
    }
  }
}
