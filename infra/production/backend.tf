# state は S3 に置く（バケットは infra/state で作る）。同時に apply しないように、S3 のロックを使う。
# ここには変数が使えないので、terraform.tfvars と同じ値を直接書く
terraform {
  backend "s3" {
    bucket       = "sumika-tfstate-8355feb9"
    key          = "production/terraform.tfstate"
    region       = "ap-northeast-1"
    profile      = "sumika-profile"
    encrypt      = true
    use_lockfile = true
  }
}
