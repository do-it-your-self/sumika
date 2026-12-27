# Terraform の state を置くバケット。infra/ の各フォルダーが、別々のキーに書く。
# state には、シークレットが入ることがあるので、外には公開しない
resource "aws_s3_bucket" "state" {
  # backend の設定には変数が使えないので、名前を固定する。
  # 別の AWS アカウントで使うときは、ここと各フォルダーの backend.tf の名前を変える
  bucket = "sumika-tfstate-8355feb9"

  # 消すと、作ったリソースを Terraform で管理できなくなる
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket = aws_s3_bucket.state.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# state を壊したときに、前のものへ戻せるようにする
resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id

  versioning_configuration {
    status = "Enabled"
  }
}

# 通信は HTTPS だけにする
data "aws_iam_policy_document" "https_only" {
  statement {
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.state.arn, "${aws_s3_bucket.state.arn}/*"]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "state" {
  bucket = aws_s3_bucket.state.id
  policy = data.aws_iam_policy_document.https_only.json

  # 同じバケットの設定は、同時に変えると失敗することがある
  depends_on = [aws_s3_bucket_public_access_block.state]
}
