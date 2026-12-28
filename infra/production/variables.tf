# 値は terraform.tfvars に置く

variable "aws_account_id" {
  description = "作る先の AWS アカウント ID"
  type        = string
}

variable "aws_profile" {
  description = "使う AWS CLI のプロファイル名"
  type        = string
}

variable "aws_region" {
  description = "作る先のリージョン。あとから変えると、DB とファイルを移すことになる"
  type        = string
}

variable "site_url" {
  description = "画面を公開するアドレス（例: https://sumika.<Cloudflare のサブドメイン>.workers.dev）"
  type        = string

  validation {
    condition     = can(regex("^https://[a-z0-9.-]+$", var.site_url))
    error_message = "https:// から始め、最後に / を付けないでください。"
  }
}
