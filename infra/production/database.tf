# 本番の DB。同じ AWS アカウントとリージョンの Lightsail からだけつながる。
# 過去 7 日のバックアップが、自動で残る
resource "aws_lightsail_database" "main" {
  relational_database_name = "sumika"
  availability_zone        = "${var.aws_region}a"
  blueprint_id             = "postgres_18"
  bundle_id                = "micro_2_0"

  master_database_name = "sumika"
  master_username      = "sumika"
  master_password      = random_password.database.result

  backup_retention_enabled = true
  publicly_accessible      = false
  final_snapshot_name      = "sumika-final"

  # 消すと、自動のバックアップも消える
  lifecycle {
    prevent_destroy = true
  }
}

# 接続先の URL にそのまま書けるように、記号を使わない。state にも残るので、state のバケットは公開しない
resource "random_password" "database" {
  length  = 40
  special = false
}
