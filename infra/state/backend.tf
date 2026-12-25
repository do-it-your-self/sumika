# state は S3 に置く（バケットは infra/state で作る）。同時に apply しないように、S3 のロックを使う。
# バケットがまだ無いアカウントで作るときは、このファイルを外して apply し、戻してから terraform init -migrate-state を動かす
# ここには変数が使えないので、terraform.tfvars と同じ値を直接書く
terraform {
  backend "s3" {
    bucket       = "sumika-tfstate-8355feb9"
    key          = "state/terraform.tfstate"
    region       = "ap-northeast-1"
    profile      = "sumika-profile"
    encrypt      = true
    use_lockfile = true
  }
}
