# デプロイのときに読む設定。api/ の下は、最後の名前のまま、API の環境変数になる。
# ANTHROPIC_API_KEY と OPENAI_API_KEY と、ファイルを読み書きするキーは、infra/scripts/set_production_secrets.py で入れる
resource "aws_ssm_parameter" "database_url" {
  name = "/sumika/production/api/DATABASE_URL"
  type = "SecureString"
  value = format(
    "postgresql+psycopg://%s:%s@%s:%s/%s?sslmode=require",
    aws_lightsail_database.main.master_username,
    random_password.database.result,
    aws_lightsail_database.main.master_endpoint_address,
    aws_lightsail_database.main.master_endpoint_port,
    aws_lightsail_database.main.master_database_name,
  )
}

resource "aws_ssm_parameter" "uploads_bucket" {
  name  = "/sumika/production/api/UPLOADS_BUCKET"
  type  = "String"
  value = aws_s3_bucket.files.bucket
}

resource "aws_ssm_parameter" "site_url" {
  name  = "/sumika/production/site/URL"
  type  = "String"
  value = var.site_url
}
