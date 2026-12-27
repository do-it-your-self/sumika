# documents/ に物件の資料に添えた PDF や画像を、scans/ にスキャンを置く。外には公開しない。
# 書くのは API とスクリプトだけ。画面は、API が渡した短い間だけ使える URL で、スキャンを読む
resource "aws_s3_bucket" "uploads" {
  # バケットの名前は、ほかの人のものとも重ねられないので、後ろの文字は AWS に決めてもらう
  bucket_prefix = "sumika-uploads-"
}

resource "aws_s3_bucket_public_access_block" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# 開発中は、いくつものブランチが同じバケットを使う。
# あるブランチで消したファイルを、ほかのブランチがまだ使っていても、戻せるようにする
resource "aws_s3_bucket_versioning" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "uploads" {
  # バージョニングを有効にしてから作る
  bucket = aws_s3_bucket_versioning.uploads.bucket

  # scans/ は入れない。スキャンは作り直しに時間がかかるので、消したり上書きしたりしても戻せるように残す。
  # documents/ のほかは、documents/ に分ける前に資料などを置いていた所
  dynamic "rule" {
    for_each = ["documents", "properties", "property-images", "memos"]

    content {
      id     = "delete-removed-${rule.value}"
      status = "Enabled"

      filter {
        prefix = "${rule.value}/"
      }

      noncurrent_version_expiration {
        noncurrent_days = 30
      }

      expiration {
        expired_object_delete_marker = true
      }
    }
  }

  rule {
    id     = "delete-unfinished-uploads"
    status = "Enabled"
    filter {}

    # 大きいファイルは分けて送るので、途中で失敗すると、送った分だけが残る
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

# 画面が、API から受け取った URL で、スキャンを直接読めるようにする。
# 本番の画面のアドレスが決まったら、ここに足す
resource "aws_s3_bucket_cors_configuration" "uploads" {
  bucket = aws_s3_bucket.uploads.id

  cors_rule {
    allowed_methods = ["GET"]
    allowed_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
    max_age_seconds = 3600
  }
}

# バックエンドが、資料のファイルを読み書きするときに使う利用者。
# できるのは、資料用のバケット（名前が sumika-uploads- で始まるもの）の中の読み書きだけ。
# アクセスキーは Terraform では作らない（state にシークレットを残さないため）。
# aws iam create-access-key で作り、backend/.env に書く
resource "aws_iam_user" "uploads" {
  name = "sumika-uploads"
}

data "aws_iam_policy_document" "uploads" {
  statement {
    sid       = "ReadAndWriteFiles"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["arn:aws:s3:::sumika-uploads-*/*"]
  }

  statement {
    sid       = "FindBuckets"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = ["arn:aws:s3:::sumika-uploads-*"]
  }
}

resource "aws_iam_user_policy" "uploads" {
  name   = "sumika-uploads-files"
  user   = aws_iam_user.uploads.name
  policy = data.aws_iam_policy_document.uploads.json
}
