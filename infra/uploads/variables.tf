# 違う AWS プロジェクトやリージョンに作る事故を防ぐため、既定値は置かない

variable "aws_profile" {
  description = "使う AWS CLI のプロファイル名"
  type        = string
}

variable "aws_region" {
  description = "作る先のリージョン。あとから変えると、置いてあるファイルを移すことになる"
  type        = string
}
