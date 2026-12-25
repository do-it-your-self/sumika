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
  description = "作る先のリージョン。あとから変えると、置いてあるファイルを移すことになる"
  type        = string
}
