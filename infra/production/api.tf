# API を動かすコンテナーサービス。HTTPS の URL が付く。
# イメージと環境変数は、デプロイ（.github/workflows/deploy.yml）が入れる
resource "aws_lightsail_container_service" "api" {
  name  = "sumika"
  power = "small"
  scale = 1
}
